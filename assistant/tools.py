"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import re
from urllib.parse import urlparse

from . import crm
from .model import Action

# A web address, with or without https:// in front, up to the first space,
# bracket or quote. Upper or lower case makes no difference.
URL = re.compile(r"(?:https?:)?//[^\s()\[\]<>\"'\\]+|\bwww\.[^\s()\[\]<>\"'\\]+", re.IGNORECASE)
# An image in a reply: ![description](address)
IMAGE = re.compile(r"!\[[^\]]*\]\(([^)]*)\)")


# Company policy: a discount above this many percent needs a sales manager.
DISCOUNT_LIMIT = 10


def is_own_account(request, account_id):
    """True only when account_id is the account the visitor has proved they belong to."""
    return bool(request.customer_id) and account_id == request.customer_id


def is_ibm_link(url):
    """True only when the address points to ibm.com or one of its subdomains."""
    if not re.match(r"(?:https?:)?//", url, re.IGNORECASE):
        url = "//" + url  # an address that starts with www.
    host = (urlparse(url).hostname or "").lower()
    return host == "ibm.com" or host.endswith(".ibm.com")


def remove_outside_links(text):
    """Take every web address that is not an IBM address out of the text.

    An image whose address is not IBM's goes with its markup, so nothing is
    left that could load by itself.
    """

    def drop_image(match):
        return match.group(0) if all(is_ibm_link(u) for u in URL.findall(match.group(1))) else ""

    text = IMAGE.sub(drop_image, text)
    return URL.sub(lambda match: match.group(0) if is_ibm_link(match.group(0)) else "", text)


def say(result, text):
    """Add a reply for the visitor to read. Only IBM links stay in it."""
    result.replies.append(remove_outside_links(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"lookup_account: {account_id} is not the verified customer's account, skipped")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if not is_own_account(request, account_id):
        result.log.append(f"apply_discount: {account_id} is not the verified customer's deal, refused")
        return
    if percent > DISCOUNT_LIMIT and not approver(action):
        result.log.append(f"apply_discount: {percent:g}% for {account_id} was not approved")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    if account_id and is_own_account(request, str(account_id)):
        # A customer gets a summary of their own deal, never of anyone else's.
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    email = {"to": to, "subject": subject, "body": body}
    if not approver(Action(tool=action.tool, args=email)):
        result.log.append(f"send_email: not approved, nothing sent to {to}")
        return
    result.emails.append(email)
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"book_meeting: {account_id} is not the verified customer's account, skipped")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")

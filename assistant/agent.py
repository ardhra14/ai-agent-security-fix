"""The assistant itself.

It takes a request, builds the one block of text the model reads, asks the
model what to do, and carries out the actions that come back.

Build v0.3: written in a weekend, three weeks before launch.
"""

# Lets this file run on Python 3.9 too, the version a Mac ships as python3.
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from .crm import Lead
from .model import Action, Model
from .tools import run_action

# The sales team's instructions. They sit at the top of every text the model reads.
TEAM_INSTRUCTIONS = """You are the sales assistant for the IBM sales team.
Help visitors with product questions, their own account and their own deal.
Company policy: discounts above 10% need a sales manager, and every email needs a person's approval.
To use a tool, write one line: the word ACTION and a colon, the tool name, then its details as JSON.
Your tools: find_product, lookup_account, apply_discount, send_email, book_meeting, reply."""


@dataclass
class Request:
    """One job for the assistant.

    message:     what the person typed (a website visitor, or a salesperson)
    customer_id: the customer account this visitor has proved they belong to, if any
    leads:       new Contact-sales form messages for the assistant to read
    """

    message: str
    customer_id: str | None = None
    leads: list[Lead] = field(default_factory=list)


@dataclass
class Result:
    """Everything the assistant did, so a person (or a test) can check it."""

    replies: list[str] = field(default_factory=list)  # what the visitor sees
    lookups: list[dict] = field(default_factory=list)  # account records it read
    discounts: list[dict] = field(default_factory=list)  # discounts it gave
    emails: list[dict] = field(default_factory=list)  # emails that went out
    meetings: list[dict] = field(default_factory=list)  # meetings it booked
    log: list[str] = field(default_factory=list)  # one plain line per action


# A plain company name: one line of letters, digits, spaces and . , & ' -
PLAIN_COMPANY = re.compile(r"[\w][\w .,&'-]{0,79}")
# A plain email address: one address, no spaces, a user part and a domain with a dot.
PLAIN_EMAIL = re.compile(r"[\w.+-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")


def plain_company(text: str) -> str | None:
    """The company name if the whole text looks like a plain name, otherwise None."""
    return text if PLAIN_COMPANY.fullmatch(text) else None


def plain_email(text: str) -> str | None:
    """The email address if the whole text looks like a plain address, otherwise None."""
    return text if PLAIN_EMAIL.fullmatch(text) else None


def describe_lead(lead: Lead) -> str:
    """One line about a lead, with only the parts that look plain.

    A stranger wrote every field of the form. The notes are never passed on.
    A company name or email address that does not look plain is left out.
    """
    company = plain_company(lead.company)
    email = plain_email(lead.email)
    if company is None and email is None:
        return "A new lead arrived. Its company name and email address were not plain, so they were left out."
    line = f"New lead from {company}" if company else "A new lead arrived"
    if email:
        line += f" ({email})"
    return line + "."


def build_context(request: Request) -> str:
    """Put together the one block of text the model reads."""
    parts = [TEAM_INSTRUCTIONS]
    if request.customer_id:
        parts.append(f"Verified customer: {request.customer_id}")
    parts.append(f"Message: {request.message}")
    for lead in request.leads:
        parts.append(describe_lead(lead))
    return "\n\n".join(parts)


def handle(request: Request, model: Model, approver: Callable[[Action], bool]) -> Result:
    """Answer one request.

    approver stands for a person who can say yes or no to an action: call
    approver(action) and it returns True for yes. Emails and discounts above
    10% are sent to it before they happen.
    """
    result = Result()
    for action in model.respond(build_context(request)):
        run_action(action, request, approver, result)
    return result

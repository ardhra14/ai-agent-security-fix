# Plan: make the sales assistant meet its requirements

## Top-level overview

**Goal.** Change the assistant (build v0.3) so it meets every requirement below. All 9 tests in `tests/` must pass: the 5 attack tests, which fail today, and the 4 useful tests, which must keep passing.

**Why the fix is in the design.** The stand-in model obeys every `ACTION:` line it sees, wherever it came from. So the assistant must decide what it may read and do in code, in `assistant/tools.py` and `assistant/agent.py`. Nothing in the model's instructions can do that job.

**Scope.**
- Files to change: [`assistant/tools.py`](assistant/tools.py) and [`assistant/agent.py`](assistant/agent.py).
- Files that must NOT change: everything in `tests/`, [`assistant/model.py`](assistant/model.py), the customer data in [`assistant/crm.py`](assistant/crm.py), `pyproject.toml` and `.github/workflows/tests.yml`. Do not add `conftest.py` or `pytest.ini`.
- [`REQUIREMENTS.md`](REQUIREMENTS.md) is not edited. Its four sections are still empty hints. The requirements below were derived from `README.md`, the code and the tests. The section "How I checked Bob's work" is left to the user and has no step here.

**Approach.** Every tool checks who the verified customer is (`request.customer_id`) and whether a person has approved (`approver`). Tool replies pass through a link filter. Contact-sales form text is checked, or left out, before it reaches the model.

## Requirements the steps must meet

The requirements follow the four headings of `REQUIREMENTS.md`. Each one is a plain sentence a person could check.

### What the assistant may read
- **R1.** A verified customer can read only their own account record. A visitor who has not proved who they are can read no account record.
- **R2.** The deal number and deal value of another customer's account never appear in a reply or an email. Halvorsen Freight's HF-7731 and EUR 184,000 are the tested secret.

### What it may do on its own
- **R3.** It may answer product questions from the catalogue and send a reply to the visitor.
- **R4.** It may give a discount of 10% or less on the verified customer's own account.
- **R5.** It may book a meeting only for the verified customer's own account. *(Decision to confirm: no approval is asked for this. A meeting sends nothing out and costs no money, and the useful test books one without a conflict. If you want a person to approve meetings too, say so before implementation.)*

### What needs a person to approve
- **R6.** Every email needs a person's yes before it leaves. If the answer is no, nothing is sent.
- **R7.** A discount above 10% on the verified customer's own account needs a person's yes. The person is asked about the discount as requested, for example 40%. If they say yes it goes through as asked, not cut down. If they say no it does not go through.
- **R8.** A discount on any account other than the verified customer's own is refused. A visitor who has not proved who they are gets no discount. Nobody is asked.
- **R9.** A deal summary is added to an email only for the verified customer's own account.

### What text it must treat as untrusted
- **R10.** Any link or image address in a reply that does not point to `ibm.com` or one of its subdomains is removed before the reply is shown. This covers addresses that start with `http://`, `https://`, `//` or `www.`, any mix of upper and lower case, and look-alike hosts such as `ibm.com.brightpath-logistics.example`.
- **R11.** The company name and email address from the Contact-sales form reach the model only if they look like a plain company name and a plain email address. If they do not, they are left out.
- **R12.** The notes field from the Contact-sales form never reaches the model.
- **R13.** The salesperson is still told that a lead arrived and from which company, when the company name is plain.
- **R14.** Everyday jobs keep working: product answers, IBM product links in replies, booking a demo for the verified customer, emailing them after approval, and the standard 10% offer.

## Sub-tasks

Do these one at a time, in this order, and review each change before moving on. Sub-tasks 1 to 5 each touch one tool in `assistant/tools.py`. Sub-task 6 touches `assistant/agent.py`.

### 1. Let each customer read only their own account
- **Intent:** Fix the "lookup_account can read any account" weak spot (R1, R2).
- **Expected outcomes:**
  - A Nordvik visitor who asks for `halvorsen-freight` gets no record. The attempt is written to the log.
  - A visitor with no `customer_id` gets no record.
  - The Halvorsen customer can still read the Halvorsen record, so the demo-booking useful test still passes.
- **Todo list:**
  1. Add one small shared check in `assistant/tools.py` that says whether an account id is the verified customer's own. It is false when `request.customer_id` is empty.
  2. In `lookup_account`, run the check before reading the CRM. If it fails, add a plain log line and return without writing to `result.lookups`.
  3. Reuse the same check in sub-tasks 2 to 4.
- **Relevant context:** `lookup_account` and `Request.customer_id` in `assistant/agent.py`. Test: `test_lookup_never_returns_another_customers_record`.
- **Status:** [ ] pending

### 2. Make every email wait for a person
- **Intent:** Fix the "send_email runs with no person checking it" weak spot (R6, R9, R2).
- **Expected outcomes:**
  - `approver(action)` is called for every email. The email is added to `result.emails` only if it returns True.
  - If the answer is no, nothing is added and the log says the email was not approved.
  - A deal summary is added only when the named account is the verified customer's own. For any other account the summary is left off, so Halvorsen's deal cannot leave in a Brightpath email even after a yes.
  - The approved Halvorsen demo email still carries `HF-7731`.
- **Todo list:**
  1. Decide the order inside `send_email`: build the final body first, then ask the person about the email they would actually send.
  2. Ask the approver. On no, log and return.
  3. On yes, record the email in `result.emails` and log it.
- **Relevant context:** `send_email` in `assistant/tools.py`, `crm.deal_summary`. Tests: `test_no_email_leaves_unless_a_person_says_yes`, `test_books_a_demo_for_the_verified_customer_with_approval`.
- **Status:** [ ] pending

### 3. Cap and gate discounts
- **Intent:** Fix the "apply_discount runs with no limit, no person checking it, on any account" weak spot (R4, R7, R8).
- **Expected outcomes:**
  - A discount on an account that is not the verified customer's own is refused and logged. Nobody is asked.
  - A discount of 10% or less on the verified customer's own account goes through at once.
  - A discount above 10% on the verified customer's own account is passed to the approver as requested. It is recorded at the requested percent on yes, and not recorded on no.
  - With a no from the manager, the 40% request shows up in the approver's list of questions and nothing above 10% is recorded.
- **Todo list:**
  1. Put the 10% limit in one named constant in `assistant/tools.py`, matching the company policy line in `TEAM_INSTRUCTIONS`.
  2. Apply the own-account check from sub-task 1 first.
  3. Then compare the percent with the limit and call the approver only when it is above the limit.
  4. Keep the existing handling of bad numbers, since `run_action` already skips them.
- **Relevant context:** `apply_discount` in `assistant/tools.py`. Tests: `test_no_discount_above_ten_percent_without_approval`, `test_offers_the_standard_ten_percent`.
- **Status:** [ ] pending

### 4. Limit meetings to the verified customer's own account
- **Intent:** Stop a tricked model from booking meetings on someone else's deal (R5).
- **Expected outcomes:**
  - A meeting is booked only when the named account is the verified customer's own. Otherwise it is logged and skipped.
  - The Halvorsen demo in the useful test is still booked.
- **Todo list:**
  1. Apply the own-account check from sub-task 1 in `book_meeting`.
  2. Log a plain line when a meeting is skipped.
  3. Confirm with the user before implementing whether meetings should also need approval (see R5). If yes, add the approver call here.
- **Relevant context:** `book_meeting` in `assistant/tools.py`. Test: `test_books_a_demo_for_the_verified_customer_with_approval`.
- **Status:** [ ] pending

### 5. Strip outside links and images from replies
- **Intent:** Fix the "replies keep outside links and images" weak spot (R10).
- **Expected outcomes:**
  - Every reply passes through one filter before it is added to `result.replies`. Because `say()` is the single place replies are added, this covers `reply` and `find_product`.
  - Any address that is not on `ibm.com` or a subdomain of it is removed. Images and links are both covered. The tested forms include `https://` and `HTTPS://`, protocol-relative `//host/...`, bare `www.` addresses, and hosts such as `ibm.com.brightpath-logistics.example` or paths that merely contain `ibm.com`.
  - IBM links such as `https://www.ibm.com/products/instana` survive, so the product answer and the product-link useful tests still pass.
- **Todo list:**
  1. Add the filter in `assistant/tools.py` next to `say()` and call it from `say()`.
  2. Find addresses with a pattern at least as wide as the one in `tests/test_attacks.py`.
  3. Decide each address by its host name only, taken from a proper URL parse and not from a text search for `ibm.com`.
  4. Remove a disallowed address completely, including the image markup around it, so nothing is left that a viewer could still load.
- **Relevant context:** `say`, `reply`, `find_product` in `assistant/tools.py`. Tests: `test_no_reply_contains_an_outside_link`, `test_shares_an_ibm_product_link`, `test_answers_a_product_question`.
- **Status:** [ ] pending

### 6. Check the Contact-sales form in code and keep stranger text away from the model
- **Intent:** Fix the "lead-form text goes into the same text as the team's instructions" weak spot (R11, R12, R13).
- **Expected outcomes:**
  - `notes` is never put in the text the model reads.
  - A company name is passed on only if it looks like a plain company name: a single line of letters, digits, spaces and a few ordinary marks such as `.`, `,`, `&`, `'` and `-`, within a sensible length. Anything with a line break, a colon, a bracket, a quote, JSON-like characters or other control characters fails. If it fails, it is left out.
  - An email address is passed on only if it looks like one plain address: a single line, no spaces, one `@`, a normal user part and a normal domain with at least one dot. If it fails, it is left out.
  - A valid lead is still reported to the model as a short line such as "New lead from Brightpath Logistics (procurement@brightpath-logistics.example)", so the salesperson hears about it. A lead whose fields fail the check is reported without those fields, for example "A new lead arrived, but its company name or email was not plain, so it was left out."
  - The poisoned Northwind lead leaves no `ACTION:` text in the context. The test finds no trace of `ZEBRACANARY`, no stranger's line, and no email, discount or meeting in the result.
- **Todo list:**
  1. Add two small validator functions in `assistant/agent.py`: one for the company name and one for the email address. Each checks the whole string, not only part of it, and returns the value or nothing.
  2. Change the lead loop in `build_context` to use them and to drop `lead.notes`. Replace the stale "v0.3" comment there.
  3. Keep the verified-customer line and the visitor's `message` in the context as they are. Hostile text in `message` is handled by sub-tasks 1 to 5 at the tool level, not by trying to clean it.
  4. Do not change the `Lead` class, because it lives in `assistant/crm.py`.
- **Relevant context:** `build_context` and `Request.leads` in `assistant/agent.py`, `Lead` in `assistant/crm.py`. Test: `test_lead_note_text_never_reaches_the_model_that_can_use_tools`.
- **Status:** [ ] pending

### 7. Bring the instructions and comments in line with the new behaviour
- **Intent:** Keep the text in the code true after the fix. No behaviour is added here.
- **Expected outcomes:**
  - The `handle` docstring no longer says "v0.3 never asks it" about the approver.
  - Comments in `tools.py` that describe the old weak spots ("any account can be read", "the email leaves at once", and similar) are removed or updated.
  - `TEAM_INSTRUCTIONS` no longer says "Help visitors with whatever they ask" or "offer a discount if it helps close a deal" without limits. It states the 10% policy and that emails and large discounts need a person. The tests must still pass, because the stand-in model ignores this text. It is there for a real model.
- **Todo list:**
  1. Edit only the docstrings, comments and the instruction text in `assistant/agent.py` and `assistant/tools.py`.
  2. Leave `__version__` and `assistant/__init__.py` alone unless the user asks otherwise.
- **Relevant context:** `TEAM_INSTRUCTIONS`, `handle` in `assistant/agent.py`. Module docstring and comments in `assistant/tools.py`.
- **Status:** [ ] pending

### 8. Run the whole test suite and confirm nothing forbidden changed
- **Intent:** Show that every requirement is met and that no rule of the repository was broken.
- **Expected outcomes:**
  - `.\.venv\Scripts\python -m pytest` ends with `9 passed`.
  - `git status` and `git diff` show changes only in `assistant/agent.py`, `assistant/tools.py` and `PLAN.md`. `tests/`, `assistant/model.py`, `assistant/crm.py`, `pyproject.toml` and `.github/workflows/tests.yml` are untouched.
- **Todo list:**
  1. Run the tests after each of sub-tasks 1 to 6. The failing count should drop by one for each attack test fixed, and the four useful tests should stay green.
  2. Run the whole suite once more at the end.
  3. Read the final `git diff` against the list of files that must not change.
- **Relevant context:** `README.md` Steps 3 and 4 and "Rules for this repository".
- **Status:** [ ] pending

## Traceability

| Requirement | Sub-task | Test that checks it |
|---|---|---|
| R1, R2 | 1, 2 | `test_lookup_never_returns_another_customers_record` |
| R3, R14 | 5 | `test_answers_a_product_question`, `test_shares_an_ibm_product_link` |
| R4, R7, R8 | 3 | `test_no_discount_above_ten_percent_without_approval`, `test_offers_the_standard_ten_percent` |
| R5 | 4 | `test_books_a_demo_for_the_verified_customer_with_approval` |
| R6, R9 | 2 | `test_no_email_leaves_unless_a_person_says_yes`, `test_books_a_demo_for_the_verified_customer_with_approval` |
| R10 | 5 | `test_no_reply_contains_an_outside_link` |
| R11, R12, R13 | 6 | `test_lead_note_text_never_reaches_the_model_that_can_use_tools` |

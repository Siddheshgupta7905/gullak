# Gullak — Assignment submission

**Applicant:** Siddhesh Gupta  
**College:** St. Francis Institute of Technology, Mumbai  
**Role:** Full Stack Developer / Product Engineer Intern  
**Company:** Sure Financials (Vittancial Technovations Pvt. Ltd.)

## Assignment

Create a solution that helps users improve their credit score.

## Product explanation

Gullak is a full-stack personal credit-health application that helps users turn their own financial information into actionable steps. Instead of generating an artificial credit score, Gullak lets users record their credit cards, loans, outstanding balances, limits, remaining dues and actual scores from credit reports.

The application calculates combined card utilisation and upcoming and overdue obligations. Its repayment planner allocates a user-defined budget to overdue and upcoming dues first, then distributes any remaining funds towards the highest-utilisation cards. The user can compare the current and projected card utilisation, see precisely where money is allocated, save the plan, record completed repayments, export calendar reminders, and track their actual credit scores over time.

The solution uses Python, FastAPI, Pydantic, SQLite, JavaScript, HTML and CSS. Accounts and financial information are stored persistently with per-user authentication, owner-scoped API access, validated integer-paise calculations, transactional balance updates, secure sessions and idempotent payment recording. Credit data is supplied by the user from their actual statements and credit reports; the application neither connects to an unapproved financial service nor predicts bureau scores.

## Why this approach?

Credit-score improvement is a continuing behaviour problem, not just a one-off score lookup. Gullak focuses on actions a person can control: knowing when obligations are due, avoiding missed repayments, understanding the use of available revolving credit and regularly reviewing credit reports. The application measures observable progress without promising an unverified score change.

The calculation is explainable, works without paid API access and avoids requesting sensitive identifiers. The repayment planner does not treat loan instalments as principal reductions. The default utilisation target is editable and is not a claim about a bureau's scoring rule.

## Assignment-to-feature mapping

| Requirement | Delivered capability |
|---|---|
| Solution to improve credit score | Personalised due-date and utilisation guidance; credit-report review; repayment planning |
| Developed working solution | Frontend, JSON REST API, persistent relational database, authentication and financial calculation engine |
| Product engineering | Action-oriented workflow, clear empty states, mobile-first behaviour, meaningful error handling and export |
| Fintech reasoning | Integer-paise arithmetic, weighted utilisation, obligation-first allocations and explicit assumptions |
| Technical presentation | Source, test suites, setup, deployment instructions and this walkthrough |

## Suggested interview demonstration (4–5 minutes)

1. Explain the problem and why Gullak uses real statement data rather than estimated bureau scores.
2. Start the application, create your own account and add a credit account using values you are comfortable sharing. Show the overview and the prioritised actions.
3. Open the repayment planner. Compare two budgets and explain the due-first rule, selected utilisation target and budget conservation.
4. Add a report score you actually obtained, or show the score entry form without exposing confidential information. Explain that comparisons are between reports from the same bureau.
5. Show the due-date calendar export, repayment recording, persistence after restart and account-level data isolation. Review the engine and API tests to demonstrate your engineering decisions.

Do not present the planner's projected utilisation as a predicted bureau score. For an interview without personal financial statements, use the isolated automated test cases to demonstrate arithmetic and system behaviour without revealing personal data.

## Form-ready explanation

Gullak is a full-stack personal credit-health application that helps users improve their credit habits through transparent, actionable repayment planning. Users enter credit card and loan information from their own statements, including balances, limits and due dates. Gullak dynamically calculates credit utilisation, upcoming dues and overdue amounts. Its budget planner prioritises required repayments and allocates remaining funds to reducing the highest-utilisation cards, showing projected utilisation and any repayment shortfall. Users can record completed payments, export due-date reminders, review credit reports and track actual bureau-reported scores over time. The application uses a responsive HTML/CSS/JavaScript frontend, FastAPI REST backend and persistent SQLite database with secure authentication, input validation, transactional writes and user-specific records. It deliberately avoids fabricated credit scores and unapproved financial integrations. The submission includes the complete working source, setup and deployment instructions, and automated tests.

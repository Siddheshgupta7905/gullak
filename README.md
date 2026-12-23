# Gullak

Gullak is a full-stack personal credit health platform that helps users manage credit accounts, plan repayments, monitor credit utilisation and track their credit scores.

## Features

- Credit health dashboard
- Credit card and loan management
- Personalised repayment planning
- Payment tracking and calendar reminders
- Credit score history and visualisation
- Secure authentication and persistent storage
- Data export and account management

## Tech Stack

- Frontend: HTML, CSS, JavaScript
- Backend: Python, FastAPI
- Database: SQLite
- Deployment: Uvicorn, Docker

## Getting Started

Clone the repository:

```bash
git clone https://github.com/Siddheshgupta7905/gullak.git
cd gullak
```
Install dependencies:
```bash
pip install -r requirements.txt
```

Start the application:

```bash
uvicorn gullak.main:app --reload
```

Open http://127.0.0.1:8000 in your browser.

## Repayment Planning

Gullak prioritises overdue and upcoming repayments before allocating surplus funds towards reducing credit card utilisation. All calculations use user-provided financial data without generating artificial credit scores.
## Author

Siddhesh Gupta  
St. Francis Institute of Technology, Mumbai

# 🎓 Campus Academic Navigator

A complete, multi-user AI-powered academic assistant web application.

## Features
- Multi-user auth (signup/login/session)
- PDF handbook upload & text extraction (pdfplumber)
- AI chatbot with TF-IDF search + rule-based NLP
- Credit tracking & course management
- Eligibility check (electives at 100cr, graduation at 160cr)
- Electives guide (from handbook or defaults)
- Fully responsive UI with animations

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run the app
python app.py
```

Open http://localhost:5000 in your browser.

## Project Structure
```
campus_navigator/
├── app.py                  # Flask backend, AI engine, all routes
├── database.db             # SQLite (auto-created)
├── requirements.txt
├── templates/
│   ├── login.html
│   ├── signup.html
│   ├── dashboard.html
│   ├── upload.html
│   ├── chat.html
│   ├── credits.html
│   ├── electives.html
│   └── eligibility.html
├── static/
│   ├── css/style.css       # Full design system
│   └── js/script.js        # Chat, drag-drop, animations
└── uploads/                # User PDFs (auto-created, per-user)
    └── {user_id}/
```

## Color Palette
- `#66281f` Dark Berry Brown
- `#994d47` Rosewood Red  
- `#9d8361` Almond Cream
- `#bfb9a3` Soft Beige
- `#e6e5d5` Light Cream

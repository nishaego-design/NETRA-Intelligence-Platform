
# NETRA — Intelligence Platform

### Explore Data. Visualize Connections. Understand Patterns.

NETRA is a Python Flask-based educational web application designed to organize, visualize, and analyze relationships between fictional entities through an interactive intelligence dashboard.

## Application Screenshots

### 1. Dashboard
![NETRA Dashboard](screenshots/dashboard.webp)

### 2. Network Visualization
![Network Visualization](screenshots/network.webp)

### 3. Entity Explorer
![Entity Explorer](screenshots/entities.webp)

### 4. Analytics Dashboard
![Analytics Dashboard](screenshots/analytics.webp)

## Features

- **Dashboard:** Overview of entities, relationships, and system statistics.
- **Entity Explorer:** Add, view, edit, and manage entities.
- **Relationship Explorer:** Create and manage entity relationships.
- **Network Visualization:** Interactive visualization of entity connections.
- **Analytics Dashboard:** Statistical summaries and graphical analysis.
- **AI Analysis:** Explainable rule-based observations from dataset patterns.
- **Import Center:** CSV validation and import with duplicate detection.
- **Reports:** Generate summaries and export records to CSV.
- **Security:** CSRF protection, input validation, and safe CSV exports.

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web application framework |
| SQLite | Database management |
| HTML5 | Web page structure |
| CSS3 | Interface design |
| JavaScript | Interactive functionality |
| Plotly | Analytics visualization |
| Vis.js | Network visualization |
| Flask-WTF | CSRF protection |

## Project Structure

```text
NETRA/
│
├── app.py
├── database.py
├── config.py
│
├── data/
│   └── netra.db
│
├── modules/
│   └── ai_analysis.py
│
├── templates/
│   ├── index.html
│   ├── entities.html
│   ├── relationships.html
│   ├── network.html
│   ├── analytics.html
│   ├── ai_analysis.html
│   ├── reports.html
│   ├── import.html
│   ├── add_entity.html
│   ├── edit_entity.html
│   └── edit_relationship.html
│
├── static/
│   └── style.css
│
├── screenshots/
│   ├── dashboard.webp
│   ├── network.webp
│   ├── entities.webp
│   └── analytics.webp
│
├── requirements.txt
├── .gitignore
└── README.md
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/nishaego-design/NETRA-Intelligence-Platform.git
```

### 2. Navigate to the project folder

```bash
cd NETRA-Intelligence-Platform
```

### 3. Create a virtual environment

```bash
python -m venv venv
```

### 4. Activate the virtual environment

Windows:

```bash
venv\Scripts\activate
```

### 5. Install dependencies

```bash
pip install -r requirements.txt
```

### 6. Run the application

```bash
python app.py
```

### 7. Open in your browser

```text
http://127.0.0.1:5000/
```

## Application Modules

| Module | Description |
|---|---|
| Dashboard | System overview and statistics |
| Entity Explorer | Entity management |
| Relationship Explorer | Relationship management |
| Network Visualization | Interactive connection graph |
| Analytics | Statistical charts |
| AI Analysis | Rule-based dataset observations |
| Import Center | CSV validation and importing |
| Reports | Data summaries and CSV exports |

## Security Features

- CSRF protection for form submissions.
- Input validation for entity and relationship records.
- Parameterized SQLite queries.
- CSV file validation and duplicate detection.
- Safe CSV export against spreadsheet formula injection.
- Synthetic demonstration data.

## Educational Use Disclaimer

NETRA is an educational demonstration project that uses fictional or synthetic data.

The relationships and statistical patterns displayed by the application do not establish criminal activity, wrongdoing, or proof of association.

This project demonstrates Python web development, database management, data visualization, and basic analytical techniques.

## Author

Developed as an educational software development project.

---

**NETRA — Intelligence Platform**

*Explore Data. Visualize Connections. Understand Patterns.*

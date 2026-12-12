# NETRA — Intelligence Platform

**A Python-based educational platform for fictional entity and relationship analysis.**

NETRA is a web-based application designed to organize, visualize, and analyze relationships between fictional entities using an interactive dashboard.

## Features

- **Dashboard:** Overview of entities, relationships, and system modules.
- **Entity Explorer:** Add, view, edit, search, and manage entities.
- **Relationship Explorer:** Create and manage relationships between entities.
- **Network Visualization:** Explore entity connections visually.
- **Analytics Dashboard:** View charts and statistical summaries.
- **AI Analysis:** Generate observations from the available dataset.
- **Import Center:** Import entity records using CSV files.
- **Reports:** View summaries and export CSV data.

## Technologies Used

- Python
- Flask
- SQLite
- HTML5
- CSS3
- JavaScript
- Plotly
- Vis.js

## Project Structure

```text
NETRA/
│
├── app.py
├── database.py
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
│   └── import.html
│
├── static/
│   └── style.css
│
└── README.md
```

*Note: The structure above shows the main project files. Your actual folder may contain additional files.*

## Installation and Setup

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
```

### 2. Open the project folder

```bash
cd NETRA
```

### 3. Install Flask

```bash
python -m pip install flask
```

Install any other dependencies required by the project.

### 4. Run the application

```bash
python app.py
```

### 5. Open in your browser

```text
http://127.0.0.1:5000/
```

## Application Modules

| Module | Purpose |
|---|---|
| Dashboard | System overview |
| Entity Explorer | Entity management |
| Relationship Explorer | Relationship management |
| Network Visualization | Visual connection exploration |
| Analytics | Statistical charts |
| AI Analysis | Dataset-based observations |
| Import Center | CSV data import |
| Reports | Summaries and data export |

## Educational Use Disclaimer

NETRA is an educational demonstration project that uses fictional or synthetic data.

Relationships and statistical patterns displayed by the application do not establish criminal activity, wrongdoing, or proof of association.

The platform is intended for learning about Python web development, databases, data visualization, and basic analytical techniques.

## Author

Developed as a learning project.

---

**NETRA — Intelligence Platform**  
*Explore Data. Visualize Connections. Understand Patterns.*
# MARS Streamlit Desk

**Alag repo.** Purana `mars-closer-bot` (Node/VPS web) ko touch nahi kiya.

Yeh Streamlit app se MARS portal pe:
- Ticket **Close** (manual / sheet se list)
- **Assign to FE** (incident list + site sheet)

Google Sheet ya Excel (`.xlsx`) dono chal sakte hain.

## Local run

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
streamlit run app.py
```

Browser me `http://localhost:8501` khulega.

## VPS (Oracle) pe

```bash
git clone https://github.com/rchaurasiya1075/mars-streamlit-desk.git
cd mars-streamlit-desk
pip install -r requirements.txt
playwright install --with-deps chromium
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

Firewall me port **8501** open rakho.

## Folder

| Path | Kaam |
|------|------|
| `app.py` | Streamlit UI |
| `mars/portal.py` | Login, desk open, search |
| `mars/close_flow.py` | Close ticket |
| `mars/assign_flow.py` | Assign to FE |
| `mars/sheets.py` | Google Sheet CSV / Excel |
| `mars/rules.py` | Close remark rules |

## Note

- Portal URL, user, password **session** me rehte hain — server pe save nahi.
- Stop = Streamlit page refresh / browser band; naya run dubara Start se.
- Production me secrets ke liye `.streamlit/secrets.toml` use kar sakte ho (optional).

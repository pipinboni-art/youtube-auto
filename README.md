# YouTube Auto
A simple Flask app to schedule uploads to YouTube (prototype). Replace placeholders with real Google OAuth credentials.

## Quick start
- Copy `.env.example` to `.env` and set secrets.
- Install dependencies `pip install -r requirements.txt`
- Run `python app.py`
- Open `http://127.0.0.1:5000/` and login with `admin` / `12345`

## Notes
- This demo uses placeholder upload functions. Implement OAuth + resumable upload in `youtube_helper.py`.

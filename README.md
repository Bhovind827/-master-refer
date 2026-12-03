# Master Refer starter

This is a starter project for a legitimate referral directory with a Telegram bot, website, and admin dashboard.

## Important limitations
- This does not bypass OTP or another app's verification.
- A referral link click is not a successful referral.
- The dashboard only marks a conversion verified after you have evidence from the partner's official API/postback or a documented manual review.
- Do not add partner links unless you are authorized to promote them and their terms allow it.
- This starter does not process withdrawals or hold user funds.

## Setup
1. Install Python 3.10+.
2. In this folder run: `pip install -r requirements.txt`
3. Set environment variables (never put secrets in source code):
   - `BOT_TOKEN` = your NEW token from BotFather
   - `ADMIN_ID` = `8325075830`
   - `ADMIN_PASSWORD` = a strong unique password
   - `FLASK_SECRET` = a long random secret
   - `BASE_URL` = your deployed HTTPS website URL (for local testing use http://localhost:5000)
4. Run: `python app.py`
5. Open `http://localhost:5000/login` for the admin dashboard.
6. In admin, add the official partner referral URLs for Yono Master / AdPe only if you have permission and the links are genuine.
7. Set `BASE_URL` to the public HTTPS domain before using invite links in production.

## Telegram
Open `https://t.me/YourBotUsername` and press Start. Users receive a unique referral code and website invite link. `/apps` lists active partner apps.

## Production checklist
- Deploy behind HTTPS.
- Use a strong `ADMIN_PASSWORD` and `FLASK_SECRET`.
- Keep `.env` and database private; never upload secrets to GitHub.
- Add official partner conversion API/postback before automatic verification.
- Back up the database.

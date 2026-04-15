# Google Sheets import

1. Create a Google Cloud service account and enable the Google Sheets API for the project.
2. Download the service account key as `credentials.json`.
3. Place the file at `/Users/dan/backend/secrets/credentials.json`.
4. Add the spreadsheet id to `GOOGLE_SHEETS_SPREADSHEET_ID` in your environment.
5. Share the Google Sheet with the service account email from `credentials.json`.
6. Open Django admin and go to `Import job logs`.
7. Click `Синхронизировать Components` or `Синхронизировать ReadyPCs`.

Notes:

- If you want to use another location for the file, set `GOOGLE_SERVICE_ACCOUNT_FILE`.
- By default the importers read `Components!A:ZZ` and `ReadyPCs!A:ZZ`.
- Required columns in the sheet: `SKU`, `Name`, `Price` (case-insensitive; common Russian aliases are also supported).
- All other non-empty columns from `Components` and `ReadyPCs` are saved into `Product.specs`.

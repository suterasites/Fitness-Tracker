# Fitness and Health Database

Personal training database for running (Strava) and gym (Strong app).

## How it works
- **Strava runs**: pulled via Strava API into `data/strava/`
- **Gym sessions**: imported from Strong CSV exports into `data/gym/`
- **Nutrition**: daily totals manually logged in `logs/nutrition.md`, parsed into `data/nutrition/diary.sqlite` (MFP has no public API and blocks scraping)
- **Soccer**: manually logged in `soccer/` (ANSC — Tue/Thu training + Sat matches)
- **Analysis**: on-demand. Ask Claude to review trends, suggest adjustments, or compare periods.
- **Recommendations only**: Claude suggests, you decide.

## Folder structure
```
Fitness and Health/
├── athlete_profile.md         # Your stats, goals, PBs
├── config/
│   ├── strava_credentials.md  # API keys (DO NOT COMMIT)
│   └── goals.md               # Specific targets
├── data/
│   ├── strava/                # Run activities (JSON)
│   ├── gym/                   # Strong CSV imports + parsed sessions
│   └── nutrition/             # diary.sqlite generated from logs/nutrition.md
├── scripts/
│   ├── strava_sync.py         # Pull latest runs from Strava
│   ├── strong_import.py       # Parse Strong CSV exports
│   └── nutrition_parse.py     # Load logs/nutrition.md into diary.sqlite
├── soccer/
│   ├── training.md            # Tue/Thu training sessions
│   └── matches.md             # Saturday matches
├── analysis/
│   ├── running_trends.md      # Current running analysis
│   ├── strength_trends.md     # Current lifting analysis
│   └── recommendations.md     # Active recommendations
└── logs/
    ├── weekly_notes.md        # Subjective notes (sleep, energy, soreness)
    └── nutrition.md           # Daily kcal + macro log (copied from MFP)
```

## Setup checklist
1. Fill in `athlete_profile.md` with stats and PBs
2. Fill in `config/goals.md` with specific targets
3. Create a Strava API app: https://www.strava.com/settings/api
4. Drop credentials into `config/strava_credentials.md`
5. Export Strong history (Strong app > Settings > Export Data) to `data/gym/strong_export.csv`
6. Ask Claude to run the first sync

## Common asks
- "Sync Strava and analyse last 4 weeks of running"
- "Import latest Strong export and show bench press progression"
- "Review volume this week vs last 4 weeks"
- "What should I adjust for next week?"

# 🏈 Playbook.ai - AI-Powered Fantasy Football Bot

A smart fantasy football assistant that automatically optimizes your weekly lineups using advanced algorithms and real-time data from Sleeper API.

## ✨ Features

- **🤖 AI Lineup Optimization**: Uses Google OR-Tools for optimal player selection
- **📊 Real-time Data**: Syncs with Sleeper API for live player data and projections  
- **⚖️ Risk Analysis**: Incorporates risk-adjusted projections and variance analysis
- **🎯 Multi-Format Support**: Works with Standard, PPR, Superflex, and custom scoring
- **🔌 RESTful API**: Full API for integration with other tools
- **⏰ Automated Updates**: Scheduled data synchronization and projections

## 🚀 Quick Deploy

Deploy to Railway in minutes:
```bash
npm install -g @railway/cli
railway login
railway up
```

## 🛠️ Tech Stack

- **Backend**: Python 3.11+, FastAPI, SQLAlchemy
- **Optimization**: Google OR-Tools, Advanced Algorithms
- **Data**: Sleeper API, SQLite/PostgreSQL
- **Deployment**: Docker, Railway, Render ready

## 📊 What It Does

1. **Syncs your league data** from Sleeper API
2. **Analyzes player projections** and risk factors
3. **Optimizes your lineup** for maximum expected points
4. **Provides detailed analysis** and recommendations

## 🏗️ Architecture

```
fantasybot/
├── api/                 # FastAPI endpoints
│   ├── leagues.py      # League management
│   ├── lineup.py       # Lineup optimization
│   ├── waivers.py      # Waiver wire analysis
│   └── sync.py         # Data synchronization
├── core/               # Core functionality
│   ├── config.py       # Configuration management
│   ├── db.py          # Database models
│   └── logging.py     # Logging setup
├── data/              # Data providers
│   ├── providers/     # API integrations
│   └── sync.py        # Data synchronization
├── domain/            # Business logic
│   ├── optimizer.py   # Lineup optimization engine
│   ├── projections.py # Player projections
│   └── scoring.py     # Fantasy scoring rules
└── tests/             # Test suite
```

## 🚀 Getting Started

### Prerequisites
- Python 3.11+
- Sleeper account
- Git

### Installation

1. **Clone the repository**
```bash
git clone https://github.com/krishs0404/Playbook.ai.git
cd Playbook.ai
```

2. **Install dependencies**
```bash
cd fantasybot
pip install -r requirements.txt
```

3. **Configure environment**
```bash
cp test.env .env
# Edit .env with your Sleeper username
```

4. **Run the application**
```bash
uvicorn main:app --reload
```

5. **Access the API**
- API: http://localhost:8000
- Docs: http://localhost:8000/docs

## 📋 API Endpoints

- `GET /` - Health check
- `GET /health` - Detailed health status
- `POST /sync/full` - Sync all data from Sleeper
- `POST /lineup/optimize` - Optimize lineup for a roster
- `GET /leagues` - List user's leagues
- `GET /waivers` - Get waiver wire recommendations

## 🔧 Configuration

Set these environment variables:
- `SLEEPER_USERNAME`: Your Sleeper username
- `SEASON`: NFL season (default: 2025)
- `DB_URL`: Database connection string
- `LOG_LEVEL`: Logging level (INFO, DEBUG, etc.)

## 🧪 Testing

Run the test suite:
```bash
python -m pytest tests/ -v
```

## 🚀 Deployment

### Railway (Recommended)
```bash
npm install -g @railway/cli
railway login
railway up
```

### Render
Connect your GitHub repo and use the provided `render.yaml`

### Docker
```bash
docker build -t fantasybot .
docker run -p 8000:8000 -e SLEEPER_USERNAME=your_username fantasybot
```

## 📈 Performance

- **Optimization Speed**: < 1 second for typical lineups
- **Data Sync**: ~30 seconds for full league sync
- **API Response**: < 100ms for most endpoints

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- [Sleeper API](https://docs.sleeper.com/) for fantasy football data
- [Google OR-Tools](https://developers.google.com/optimization) for optimization algorithms
- [FastAPI](https://fastapi.tiangolo.com/) for the web framework

---

**Perfect for fantasy football managers who want to make data-driven decisions and maximize their weekly points!** 🏆

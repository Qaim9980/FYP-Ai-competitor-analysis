# 🚀 Competitive Intelligence Platform - Production Package

## 📦 What's Included

This production package contains only the essential files needed to run the Competitive Intelligence Platform:

### Backend (Python)
- **Core Modules**: Onboarding, ProjectManager, Competitive_Analysis, AnalysisManager, Chat_and_Decision
- **API Server**: FastAPI-based REST API (`api_server.py`)
- **Utilities**: Helper functions and parsers
- **Databases**: SQLite database templates

### Frontend (React + TypeScript)
- **Modern React App**: Built with Vite, TypeScript, TailwindCSS
- **Components**: Reusable UI components
- **Pages**: Dashboard, Projects, Analysis, Settings
- **Routing**: React Router for navigation

## 🔧 Installation

### Prerequisites
- Python 3.8+
- Node.js 18+
- Ollama (for AI features)

### Backend Setup

1. **Install Python dependencies**:
```bash
pip install -r requirements-api.txt
```

2. **Additional Python packages** (if needed):
```bash
pip install requests beautifulsoup4 sqlite3
```

3. **Start Ollama** (required for AI features):
```bash
ollama serve
```

4. **Run the API server**:
```bash
python api_server.py
```
The API will be available at `http://localhost:8000`

### Frontend Setup

1. **Navigate to frontend directory**:
```bash
cd frontend-new
```

2. **Install dependencies**:
```bash
npm install
```

3. **Configure environment**:
Edit `.env` file and set:
```
VITE_API_URL=http://localhost:8000
```

4. **Start development server**:
```bash
npm run dev
```
Or build for production:
```bash
npm run build
npm run preview
```

## 🎯 Quick Start

### Option 1: Full Stack (Recommended)

**Terminal 1 - Backend**:
```bash
python api_server.py
```

**Terminal 2 - Frontend**:
```bash
cd frontend-new
npm run dev
```

Access the app at: `http://localhost:5173`

### Option 2: CLI Only

Run individual modules directly:
```bash
python Onboarding.py          # Create user profile
python ProjectManager.py      # Manage projects
python Competitive_Analysis.py # Run analysis
python AnalysisManager.py     # View results
python Chat_and_Decision.py   # AI chat & strategy
```

## 📁 File Structure

```
competitive_intelligence_production/
├── Backend (Python)
│   ├── api_server.py              # FastAPI REST API
│   ├── Onboarding.py              # User onboarding
│   ├── ProjectManager.py          # Project management
│   ├── Competitive_Analysis.py    # Analysis engine
│   ├── AnalysisManager.py         # Analysis viewer
│   ├── Chat_and_Decision.py       # AI chat & strategy
│   ├── Discover competetor.py     # Competitor discovery
│   ├── History_NLP_Pipeline.py    # NLP processing
│   ├── ollama chat model.py       # Ollama integration
│   ├── utils/                     # Helper utilities
│   ├── *.db                       # SQLite databases
│   └── requirements-api.txt       # Python dependencies
│
└── Frontend (React)
    └── frontend-new/
        ├── src/
        │   ├── components/        # UI components
        │   ├── pages/             # Page components
        │   ├── hooks/             # React hooks
        │   ├── utils/             # Utilities
        │   ├── App.tsx            # Main app
        │   └── main.tsx           # Entry point
        ├── package.json           # Node dependencies
        ├── vite.config.ts         # Vite config
        ├── tailwind.config.js     # Tailwind config
        └── index.html             # HTML template
```

## 🔐 Environment Variables

### Backend
No environment variables required by default. Ollama runs on `localhost:11434`.

### Frontend
Create/edit `frontend-new/.env`:
```env
VITE_API_URL=http://localhost:8000
```

## 🚀 Production Deployment

### Backend
```bash
# Install production ASGI server
pip install gunicorn

# Run with Gunicorn
gunicorn api_server:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

### Frontend
```bash
cd frontend-new
npm run build

# Serve the dist/ folder with any static server
# Example with serve:
npx serve -s dist -p 5173
```

## 📊 Database Files

The package includes empty database templates:
- `projects.db` - Project management
- `analysis_history.db` - Analysis tracking
- `competitive_history.db` - Historical data

These will be populated as you use the system.

## 🛠️ Troubleshooting

### Ollama Connection Issues
```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# Start Ollama
ollama serve
```

### Frontend Build Issues
```bash
# Clear cache and reinstall
rm -rf node_modules package-lock.json
npm install
```

### API Connection Issues
- Ensure backend is running on port 8000
- Check CORS settings in `api_server.py`
- Verify `.env` file in frontend

## 📝 Notes

- **No documentation files** included (kept production lean)
- **No test files** included
- **No development tools** included
- **Node modules** must be installed separately (`npm install`)

## 🎓 Support

For full documentation, refer to the development repository or contact support.

## ✅ System Requirements

- **OS**: Windows, Linux, macOS
- **Python**: 3.8 or higher
- **Node.js**: 18 or higher
- **RAM**: 4GB minimum (8GB recommended for AI features)
- **Disk**: 500MB for application + models

---

**Ready to deploy!** 🚀

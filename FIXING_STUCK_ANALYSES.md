# FIXING STUCK ANALYSES - QUICK GUIDE

## Problem
- Frontend shows analysis stuck at 20-25% with "running" status
- Backend worker has completed (100%) but frontend doesn't update
- Analysis doesn't leave the frontend view

## Root Causes
1. **Browser caching** - Frontend cached old status
2. **Database not updated** - Worker completed but DB still shows "running"
3. **Polling stopped** - Frontend stopped checking for updates

## Quick Fixes

### Fix 1: Force Refresh in Browser
```
1. Open browser DevTools (F12)
2. Go to Network tab
3. Check "Disable cache"
4. Hard refresh: Ctrl+Shift+R (Windows/Linux) or Cmd+Shift+R (Mac)
```

### Fix 2: Click Refresh Button
The updated component now has a "🔄 Refresh" button:
```
1. Click the "🔄 Refresh" button on the progress component
2. This forces a fresh fetch from the database
3. Status should update immediately
```

### Fix 3: Run Fix Script
```bash
python fix_stuck_analyses.py
```

This script will:
- Find all analyses stuck in "running" state
- Check if they actually completed (have full_report)
- Update status to "completed" or "failed" accordingly

### Fix 4: Manual Database Update
```bash
sqlite3 analysis_history.db

# Check stuck analyses
SELECT id, analysis_name, status, progress FROM analysis_runs WHERE status = 'running';

# If worker completed, update to completed
UPDATE analysis_runs SET status = 'completed', progress = 100 WHERE id = YOUR_ANALYSIS_ID;

# If worker failed, update to failed
UPDATE analysis_runs SET status = 'failed', progress = 0 WHERE id = YOUR_ANALYSIS_ID;

.quit
```

## Prevention (Already Implemented)

### Backend Changes:
✅ Added cache-control headers to `/api/analysis/{id}` endpoint
✅ Forces fresh database reads (no caching)

### Frontend Changes:
✅ Added cache-busting timestamp to API calls
✅ Added `cache: 'no-store'` to fetch requests
✅ Added manual "🔄 Refresh" button
✅ Polls main analysis endpoint (not just log endpoint)
✅ Immediate fetch on component mount

## How to Test the Fix

### Test 1: Start New Analysis
```bash
# Start analysis
curl -X POST "http://localhost:8000/api/analysis/run?token=TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"project_id":1,"competitor_websites":["example.com"]}'

# Watch it complete in frontend
# Should automatically update to 100% and show "completed"
```

### Test 2: Check Existing Stuck Analysis
```bash
# Run fix script
python fix_stuck_analyses.py

# Refresh frontend (Ctrl+Shift+R)
# Or click "🔄 Refresh" button
# Status should update
```

## Debugging

### Check Backend Status:
```bash
# Check database directly
sqlite3 analysis_history.db "SELECT id, status, progress FROM analysis_runs ORDER BY id DESC LIMIT 5;"
```

### Check Worker Logs:
```bash
# Check if worker completed
tail -20 analysis.log
# Look for: "✅ Analysis X completed successfully"
```

### Check API Response:
```bash
# Test API endpoint directly
curl "http://localhost:8000/api/analysis/123?token=TOKEN"
# Check "status" and "progress" fields
```

### Check Browser Cache:
```
1. Open DevTools (F12)
2. Go to Network tab
3. Filter by "analysis"
4. Check if requests show "(from cache)" or "(from disk cache)"
5. If yes, hard refresh: Ctrl+Shift+R
```

## Updated Component Features

The `AnalysisProgress.tsx` component now has:

1. **🔄 Refresh Button** - Force fresh data fetch
2. **Cache-busting** - Adds timestamp to prevent caching
3. **Immediate fetch** - Fetches on mount, not just on interval
4. **Better completion detection** - Checks main endpoint, not just logs
5. **Auto-complete callback** - Triggers onComplete when done

## API Endpoint Changes

### Before:
```javascript
fetch(`/api/analysis/${id}/log?token=${token}`)
// Only checked log file, could be stale
```

### After:
```javascript
fetch(`/api/analysis/${id}?token=${token}&_t=${Date.now()}`, {
  cache: 'no-store'
})
// Checks database directly with cache-busting
```

## Common Scenarios

### Scenario 1: Analysis stuck at 25%
**Cause**: Worker crashed or was killed
**Fix**: Run `python fix_stuck_analyses.py` → Mark as failed

### Scenario 2: Worker completed but frontend shows 20%
**Cause**: Browser cached old status
**Fix**: Click "🔄 Refresh" button or hard refresh browser

### Scenario 3: Multiple analyses stuck
**Cause**: Database not updated by workers
**Fix**: Run `python fix_stuck_analyses.py` → Option 2 (check completion)

### Scenario 4: Frontend won't leave progress view
**Cause**: Status not detected as completed
**Fix**: 
1. Click "🔄 Refresh"
2. If still stuck, check database: `sqlite3 analysis_history.db "SELECT status FROM analysis_runs WHERE id=X;"`
3. If status is "completed", hard refresh browser

## Verification

After applying fixes, verify:

- [ ] New analyses complete and update to 100%
- [ ] Frontend automatically detects completion
- [ ] "View Results" button appears when done
- [ ] No browser caching (check Network tab)
- [ ] Database status matches frontend display
- [ ] Worker process exits after completion

## Emergency Reset

If all else fails:

```bash
# Stop API server
pkill -f api_server.py

# Kill any stuck workers
pkill -f analysis_worker.py

# Fix database
python fix_stuck_analyses.py

# Clear browser cache completely
# Chrome: Ctrl+Shift+Delete → Clear all

# Restart API
python api_server.py

# Refresh frontend
# Hard refresh: Ctrl+Shift+R
```

## Summary of Changes

**Files Modified:**
1. ✅ `AnalysisProgress.tsx` - Better caching, refresh button
2. ✅ `api_server.py` - Cache-control headers
3. ✅ `fix_stuck_analyses.py` - Utility to fix stuck analyses

**Key Improvements:**
- No more browser caching
- Manual refresh button
- Immediate status detection
- Better completion handling
- Database-first approach (not log-first)

**Result:**
- Analyses update in real-time
- No stuck progress bars
- Proper completion detection
- Easy manual refresh if needed

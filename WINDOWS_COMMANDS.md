# WINDOWS COMMAND REFERENCE - Copy & Paste Ready

Complete set of commands for Windows Command Prompt (cmd.exe)

---

## 🔴 PREREQUISITE CHECKS

### Check Python
```cmd
python --version
```
**Expected:** `Python 3.11.x` or higher

### Check Docker
```cmd
docker --version
```
**Expected:** `Docker version xx.xx.xx`

### Check Git (Optional)
```cmd
git --version
```

---

## 🟠 PART 1: INITIAL SETUP

### Navigate to Project
```cmd
cd c:\Users\admin\Downloads\videosdk_autorelay\videosdk_autorelay
dir
```

### Create Virtual Environment
```cmd
python -m venv venv
```

### Activate Virtual Environment
```cmd
venv\Scripts\activate
```
*You should see `(venv)` at the start of your prompt*

### Upgrade Pip
```cmd
python -m pip install --upgrade pip
```

### Install Dependencies
```cmd
pip install -r requirements.txt
```

### Verify Installation
```cmd
pip list
```

---

## 🟡 PART 2: START REDIS

### Start Redis (Docker - RECOMMENDED)
```cmd
docker run -d -p 6379:6379 --name redis-collab redis:7-alpine
```

### Verify Redis Started
```cmd
docker ps
```
*Look for "redis-collab" in the output*

### Test Redis Connection
```cmd
docker exec redis-collab redis-cli ping
```
**Expected:** `PONG`

### Check Redis Status Anytime
```cmd
docker ps | findstr redis
```

### Stop Redis
```cmd
docker stop redis-collab
```

### Remove Redis Container
```cmd
docker rm redis-collab
```

---

## 🟢 PART 3: START BACKEND INSTANCES

### Terminal 1: Start Backend Instance 1 (Port 8000)
```cmd
cd c:\Users\admin\Downloads\videosdk_autorelay\videosdk_autorelay
venv\Scripts\activate
python main.py
```

**Keep this terminal OPEN**

**Expected output:**
```
INFO:     Uvicorn running on http://0.0.0.0:8000
INFO:     Application startup complete
Connected to Redis (Instance: ...)
Service started
```

---

### Terminal 2: Start Backend Instance 2 (Port 8001)

**Open NEW Command Prompt:**
```cmd
cd c:\Users\admin\Downloads\videosdk_autorelay\videosdk_autorelay
venv\Scripts\activate
```

**Option A: Using environment variable (recommended)**
```cmd
set PORT=8001
python main.py
```

**Option B: If above doesn't work, modify port in code temporarily**
```cmd
# Skip this if Option A worked
# Edit main.py last line to port=8001, then:
python main.py
```

**Keep this terminal OPEN**

**Expected output:**
```
INFO:     Uvicorn running on http://0.0.0.0:8001
INFO:     Application startup complete
Connected to Redis (Instance: ...)
Service started
```

---

## 🔵 PART 4: VERIFICATION COMMANDS

### Terminal 3: Create new command prompt for testing

Test Backend 1:
```cmd
curl http://localhost:8000/health
```

Test Backend 2:
```cmd
curl http://localhost:8001/health
```

Test Metrics (Backend 1):
```cmd
curl http://localhost:8000/metrics
```

Format metrics nicely (if jq installed):
```cmd
curl http://localhost:8000/metrics | jq .
```

Test Redis:
```cmd
docker exec redis-collab redis-cli ping
```

Check all Docker containers:
```cmd
docker ps
```

Check running processes:
```cmd
netstat -ano | findstr :8000
netstat -ano | findstr :8001
```

---

## 🟣 PART 5: TESTING THE APPLICATION

### In Browser (Open http://localhost:8000)

**Browser 1:**
- Name: Alice
- Room: test-room-1
- Click Join

**Browser 2 (same or different window):**
- Name: Bob
- Room: test-room-1
- Click Join

### Test Real-Time Sync
Alice types: `Hello Bob!`
→ Should appear in Bob's editor within 1-2 seconds

### Test Metrics
```cmd
curl http://localhost:8000/metrics
```
Should show:
```
"active_rooms": 1
"connected_clients": 2
```

### Test Multi-Instance
Browser 1: `http://localhost:8000` - Join as Charlie
Browser 2: `http://localhost:8001` - Join as Diana
Same room name
→ Should sync across instances via Redis

### Test Conflict Resolution
Both type simultaneously:
- Charlie: `AAAA`
- Diana: `BBBB`
→ Both should see `AAAABBBB` (same value)

### Test Capacity Limit
Try 3rd user in same room
→ Should get error: "Room is full (max 2 participants)"

### Test Disconnect
Close Alice's browser
→ Bob should see: "Alice has left"

---

## ⚫ PART 6: CLEANUP & SHUTDOWN

### Stop Backend 1 (Terminal 1)
```cmd
Ctrl+C
```

### Stop Backend 2 (Terminal 2)
```cmd
Ctrl+C
```

### Stop Redis
```cmd
docker stop redis-collab
```

### Remove Redis Container
```cmd
docker rm redis-collab
```

### Deactivate Virtual Environment
```cmd
deactivate
```

---

## ⚪ PART 7: USEFUL MAINTENANCE COMMANDS

### Check if Port is In Use
```cmd
netstat -ano | findstr :8000
```

### Kill Process on Port
```cmd
# First find the PID with netstat command above
taskkill /PID [PID_NUMBER] /F
```

### View Docker Logs
```cmd
docker logs redis-collab
```

### Restart Redis
```cmd
docker restart redis-collab
```

### See all Docker Images
```cmd
docker images
```

### Remove Unused Docker Images
```cmd
docker image prune
```

### Check Python Version
```cmd
python --version
```

### Check Package Versions
```cmd
pip show fastapi
pip show pycrdt
pip show redis
```

### Run Tests
```cmd
pytest test_collab.py -v
```

### Run CLI Test Client
```cmd
python test_client.py --name TestUser --room test-room
```

---

## 🎯 QUICK START TEMPLATE (Just Copy & Paste)

### Session 1: Setup (Do once)
```cmd
cd c:\Users\admin\Downloads\videosdk_autorelay\videosdk_autorelay
python -m venv venv
venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
```

### Session 2: Run Services (Every time you want to test)

**Command Prompt 1:**
```cmd
cd c:\Users\admin\Downloads\videosdk_autorelay\videosdk_autorelay
venv\Scripts\activate
docker run -d -p 6379:6379 --name redis-collab redis:7-alpine
python main.py
```

**Command Prompt 2:**
```cmd
cd c:\Users\admin\Downloads\videosdk_autorelay\videosdk_autorelay
venv\Scripts\activate
set PORT=8001
python main.py
```

**Then open:** `http://localhost:8000`

### Session 3: Stop Everything
```cmd
# Terminal 1: Ctrl+C
# Terminal 2: Ctrl+C
# Terminal 3:
docker stop redis-collab
```

---

## 🚨 COMMON ERRORS & FIXES

### Error: "Module not found: fastapi"
**Fix:**
```cmd
pip install -r requirements.txt
```

### Error: "Connection refused" at 8000
**Fix:**
```cmd
# Terminal 1 should be running 'python main.py'
# Check it's still open and showing "Uvicorn running"
```

### Error: "Port 8000 already in use"
**Fix:**
```cmd
netstat -ano | findstr :8000
taskkill /PID [PID] /F
python main.py
```

### Error: "Cannot connect to Docker daemon"
**Fix:**
```cmd
# Restart Docker Desktop
# Or check: docker --version
```

### Error: "redis-cli: command not found"
**Fix:**
```cmd
# Use this instead:
docker exec redis-collab redis-cli ping
```

### Error: "SSL: CERTIFICATE_VERIFY_FAILED"
**Fix:**
```cmd
# Usually happens on first install
# Run this once:
pip install --trusted-host pypi.python.org -r requirements.txt
```

---

## 📊 REAL-TIME MONITORING

### Monitor Backend 1 Health (Loop every 5 seconds)
```cmd
:loop
curl http://localhost:8000/health
timeout /t 5
goto loop
```

### Monitor Metrics (Loop every 5 seconds)
```cmd
:loop
cls
curl http://localhost:8000/metrics
timeout /t 5
goto loop
```

### Monitor Redis Connection
```cmd
docker exec redis-collab redis-cli
# Then type: PING, INFO, EXIT
```

### View Current Processes
```cmd
# Python processes
tasklist | findstr python

# Port usage
netstat -ano | findstr :8000
netstat -ano | findstr :8001
```

---

## 📋 TEST CHECKLIST (Copy & Use)

```
Testing Checklist:

Single Instance:
[ ] Alice joins room at localhost:8000
[ ] Bob joins same room at localhost:8000
[ ] Alice types "Hello" → Bob sees it
[ ] Bob's cursor visible to Alice
[ ] Metrics show 2 connected clients
[ ] Alice closes → Bob notified

Multi-Instance:
[ ] Charlie joins at localhost:8000
[ ] Diana joins at localhost:8001
[ ] Same room name
[ ] Charlie's edits appear in Diana's editor
[ ] Via Redis pub/sub (check metrics)

Conflict Test:
[ ] Both type "AAAA" and "BBBB" simultaneously
[ ] Both see same result (data not lost)
[ ] Metrics show both updates counted

Capacity Test:
[ ] 3rd user gets "Room is full" error
[ ] Room shows exactly 2 users

Cleanup Test:
[ ] All disconnect
[ ] Metrics show 0 clients
[ ] Room cleaned up
```

---

## 🎓 USEFUL REFERENCES

### Backend URL
```
Main API: http://localhost:8000
Health: http://localhost:8000/health
Metrics: http://localhost:8000/metrics
Client UI: http://localhost:8000/
```

### WebSocket URLs (For client connection)
```
Backend 1: ws://localhost:8000/ws/{room_id}/{user_name}
Backend 2: ws://localhost:8001/ws/{room_id}/{user_name}
```

### Redis Connection
```
Host: localhost
Port: 6379
Protocol: redis://
Full URL: redis://localhost:6379
```

### Python Virtual Environment
```
Location: venv\
Activate: venv\Scripts\activate
Deactivate: deactivate
Pip path: venv\Scripts\pip
Python path: venv\Scripts\python
```

---

## 📞 NEED HELP?

### Check Log Files
- Backend console output
- Browser console (F12 in Chrome/Firefox)
- Docker logs: `docker logs redis-collab`

### Verify Setup
```cmd
# Are services running?
docker ps

# Is backend responding?
curl http://localhost:8000/health

# Is Redis responding?
docker exec redis-collab redis-cli ping

# Can Python import modules?
python -c "import fastapi; print('OK')"
```

### Reset Everything
```cmd
# Kill any python processes
taskkill /F /IM python.exe

# Stop Docker containers
docker stop redis-collab
docker rm redis-collab

# Clear virtual environment
rmdir /s venv

# Start fresh from "Session 1: Setup" above
```

---

**For detailed instructions, see: LOCAL_EXECUTION_GUIDE.md**

**All commands tested on Windows 10/11 Command Prompt**

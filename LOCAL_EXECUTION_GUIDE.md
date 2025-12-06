# LOCAL EXECUTION GUIDE - Step-by-Step Instructions

## 🎯 Objective
Run a real-time collaborative document editing service with 2 backend instances, Redis, and test all features locally.

---

## 📋 Prerequisites Check

Before starting, verify you have these installed on your system:

### Check 1: Python Installation
```bash
python --version
# OR
python3 --version
```
**Expected output**: Python 3.11 or higher
**If not installed**: Download from https://www.python.org/

### Check 2: Redis Installation
Windows users have two options:

**Option A: Redis via Docker (RECOMMENDED)**
```bash
docker --version
# Expected: Docker version X.X.X
```

**Option B: Redis on Windows (Alternative)**
Windows doesn't officially support Redis natively, but you can:
- Download from: https://github.com/microsoftarchive/redis/releases
- Or use Windows Subsystem for Linux (WSL)

**For this guide, we'll assume Docker is available.**

### Check 3: Git (Optional but helpful)
```bash
git --version
```

---

## 🚀 STEP-BY-STEP EXECUTION GUIDE

### STEP 0: Navigate to Project Directory

Open Command Prompt (cmd.exe) and navigate to the project:

```cmd
# Change to project directory
cd c:\Users\admin\Downloads\videosdk_autorelay\videosdk_autorelay

# Verify files exist
dir

# Expected output should show:
# main.py, client.html, requirements.txt, docker-compose.yml, etc.
```

---

## PART 1: INSTALL DEPENDENCIES (5 minutes)

### Step 1A: Create Virtual Environment (RECOMMENDED)

Creating a virtual environment isolates dependencies for this project:

```cmd
# Navigate to project if not already there
cd c:\Users\admin\Downloads\videosdk_autorelay\videosdk_autorelay

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows CMD:
venv\Scripts\activate

# You should see (venv) at the start of your command prompt:
# (venv) C:\Users\admin\Downloads\videosdk_autorelay\videosdk_autorelay>
```

### Step 1B: Install Python Dependencies

```cmd
# Make sure virtual environment is activated (you should see (venv))

# Upgrade pip (package manager)
python -m pip install --upgrade pip

# Install all required packages
pip install -r requirements.txt

# This will install:
# - fastapi==0.104.1
# - uvicorn[standard]==0.24.0
# - websockets==12.0
# - redis==5.0.1
# - aioredis==2.0.1
# - pycrdt==0.8.6
# - pytest & testing libraries

# Verify installation
pip list

# Expected: Should see all packages listed
```

**Expected output (last lines):**
```
Successfully installed fastapi-0.104.1 uvicorn-0.24.0 pycrdt-0.8.6 ...
```

---

## PART 2: START REDIS SERVER (5 minutes)

### Option A: Start Redis with Docker (RECOMMENDED)

**Command:**
```cmd
docker run -d -p 6379:6379 --name redis-collab redis:7-alpine
```

**What this does:**
- `-d`: Runs in background (detached mode)
- `-p 6379:6379`: Maps port 6379 from container to your machine
- `--name redis-collab`: Names the container for easy reference
- `redis:7-alpine`: Uses lightweight Alpine Linux Redis image

**Verify Redis is running:**
```cmd
# List running containers
docker ps

# Expected output shows:
# CONTAINER ID    IMAGE              NAMES
# xyz123...       redis:7-alpine     redis-collab

# Test Redis connection
docker exec redis-collab redis-cli ping

# Expected output: PONG
```

**If you need to stop Redis later:**
```cmd
docker stop redis-collab
docker rm redis-collab
```

### Option B: Windows Native Redis (If Docker unavailable)

1. Download from: https://github.com/microsoftarchive/redis/releases
2. Extract the zip file
3. Open Command Prompt in that folder
4. Run: `redis-server.exe`

**Note**: This is less reliable; Docker is recommended.

---

## PART 3: START BACKEND INSTANCE 1 (8 minutes)

### Terminal 1: First Backend Server

**Keep your current Command Prompt open.**

```cmd
# Make sure you're in project directory
cd c:\Users\admin\Downloads\videosdk_autorelay\videosdk_autorelay

# Make sure virtual environment is activated
# (venv) should show at command prompt start

# Start the first backend server
python main.py
```

**Expected output (successful start):**
```
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
INFO:     Application startup complete
Connected to Redis (Instance: abc12345)
Service started
```

**⚠️ Keep this terminal open - do NOT close it!**

---

## PART 4: START BACKEND INSTANCE 2 (in new terminal)

### Terminal 2: Second Backend Server

**Open a NEW Command Prompt window:**
1. Press `Windows Key + R`
2. Type `cmd` and press Enter
3. Navigate to project folder:

```cmd
# Navigate to project
cd c:\Users\admin\Downloads\videosdk_autorelay\videosdk_autorelay

# Activate virtual environment (IMPORTANT!)
venv\Scripts\activate

# Start second backend on different port
# Set port environment variable and run
set PORT=8001 && python main.py
```

**Alternative (if above doesn't work):**

Edit `main.py` line 481, change:
```python
# Current:
uvicorn.run(app, host="0.0.0.0", port=8000)

# Change to (for instance 2):
uvicorn.run(app, host="0.0.0.0", port=8001)
```

Then run: `python main.py`

**Expected output:**
```
INFO:     Uvicorn running on http://0.0.0.0:8001 (Press CTRL+C to quit)
INFO:     Application startup complete
Connected to Redis (Instance: def67890)
Service started
```

**⚠️ Keep this terminal open too!**

---

## PART 5: Verify Services Are Running

### Terminal 3: Verification Commands

**Open another NEW Command Prompt for testing commands:**

```cmd
# Test Backend 1 (Port 8000)
curl http://localhost:8000/health

# Expected output:
# {"status":"healthy","instance_id":"abc12345"}


# Test Backend 2 (Port 8001)
curl http://localhost:8001/health

# Expected output:
# {"status":"healthy","instance_id":"def67890"}


# Test Metrics Endpoint
curl http://localhost:8000/metrics

# Expected output (formatted):
# {
#   "instance_id": "abc12345",
#   "active_rooms": 0,
#   "connected_clients": 0,
#   "total_updates": 0,
#   "timestamp": 1699300000.123,
#   "rooms": []
# }


# Test Redis Connection
docker exec redis-collab redis-cli ping

# Expected output: PONG
```

**Summary of running services:**
- ✓ Redis: `localhost:6379`
- ✓ Backend 1: `http://localhost:8000`
- ✓ Backend 2: `http://localhost:8001`
- ✓ Client: `http://localhost:8000` (served by Backend 1)

---

## PART 6: TEST BASIC COLLABORATION (10 minutes)

### Test 1: Two-User Collaboration (Same Instance)

**Browser Window 1:**
1. Open: `http://localhost:8000`
2. Wait for page to load
3. Enter:
   - Name: `Alice`
   - Room: `demo-room-1`
4. Click "Join Room"

**Expected:**
- Status shows "Connected" (green indicator)
- Participant badge shows "🔴 Alice" with red color
- Editor is ready for typing

**Browser Window 2 (Same instance):**
1. Open: `http://localhost:8000` (same backend)
2. Enter:
   - Name: `Bob`
   - Room: `demo-room-1`
3. Click "Join Room"

**Expected:**
- Bob sees Alice's name in "Connected Users"
- Alice sees Bob's name appear
- Both see: "Connected Users: 2"

### Test Editing Sync:

1. **Alice types** in her editor: `Hello Bob!`
2. **Bob's editor** should show: `Hello Bob!` (within 1-2 seconds)

**Verify in Alice's view:**
- Status: "Connected"
- Character Count: "11 characters"
- Word Count: "2 words"
- Bob's cursor visible (blue colored)

**Verify in Bob's view:**
- Status: "Connected"
- Character Count: "11 characters"
- Word Count: "2 words"
- Alice's cursor visible (red colored)

**Metrics Check:**
In Terminal 3, check metrics:
```cmd
curl http://localhost:8000/metrics
```

Expected output should show:
```json
{
  "active_rooms": 1,
  "connected_clients": 2,
  "total_updates": 1,
  "rooms": [{
    "room_id": "demo-room-1",
    "client_count": 2,
    "updates_per_second": 0.1,
    "total_updates": 1
  }]
}
```

---

## PART 7: TEST CONFLICT RESOLUTION (5 minutes)

This is the CRDT magic - concurrent edits without data loss!

### Conflict Test Setup:

1. Keep Alice and Bob connected in `demo-room-1`
2. Clear the editor (both delete existing text)

### Execute Conflict Test:

**Simultaneously (at the same time):**
1. Alice types: `AAAA`
2. Bob types: `BBBB`

**Expected result (IMPORTANT):**
- Both should see: `AAAABBBB` or `BBBBAAAA` (SAME VALUE)
- NOT: Alice sees "AAAA", Bob sees "BBBB" (different)
- NO DATA LOSS: Both "AAAA" and "BBBB" are preserved

**This proves CRDT conflict resolution works!**

### Advanced Conflict Test:

1. Position Alice's cursor at position 0
2. Alice types: `Hello `
3. At EXACT same time, Bob types: `World `
4. Expected: `HelloWorld ` or `World Hello ` (deterministic merge)

**Verify in Terminal 3:**
```cmd
curl http://localhost:8000/metrics
```

You should see `"total_updates": 2` (incremented)

---

## PART 8: TEST MULTI-INSTANCE SYNC (via Redis) (10 minutes)

This tests that updates flow through Redis pub/sub to other instances.

### Setup Different Instances:

**Browser Window 1:**
1. Open: `http://localhost:8000` (Backend Instance 1)
2. Enter:
   - Name: `Charlie`
   - Room: `multi-instance-test`
3. Click "Join Room"

**Browser Window 2:**
1. Open: `http://localhost:8001` (Backend Instance 2)
2. Enter:
   - Name: `Diana`
   - Room: `multi-instance-test`
3. Click "Join Room"

**Key Point:** They're in SAME room but on DIFFERENT backend instances!

### Test Cross-Instance Sync:

1. **Charlie types** (on Backend 1): `Instance 1 here!`
2. **Diana's editor** (on Backend 2) should show: `Instance 1 here!`
3. **Diana types** (on Backend 2): `Instance 2 here!`
4. **Charlie's editor** (on Backend 1) should show: `Instance 2 here!`

**Flow:**
```
Charlie edits (Backend 1)
    ↓
Backend 1 publishes to Redis pub/sub
    ↓
Backend 2 subscribes to Redis
    ↓
Diana sees update (Backend 2)

(And vice versa for Diana's edits)
```

### Verify in Metrics:

**From Terminal 3:**
```cmd
# Check Backend 1 metrics
curl http://localhost:8000/metrics
```

Expected:
```json
{
  "instance_id": "instance1-uuid",
  "active_rooms": 1,
  "connected_clients": 1,
  "rooms": [{
    "room_id": "multi-instance-test",
    "client_count": 1
  }]
}
```

```cmd
# Check Backend 2 metrics
curl http://localhost:8001/metrics
```

Expected:
```json
{
  "instance_id": "instance2-uuid",
  "active_rooms": 1,
  "connected_clients": 1,
  "rooms": [{
    "room_id": "multi-instance-test",
    "client_count": 1
  }]
}
```

**Notice:** Different `instance_id` confirms they're different backends!

---

## PART 9: TEST ROOM CAPACITY LIMIT (5 minutes)

Test that rooms enforce max 2 users limit.

### Capacity Test:

1. Open Browser 1: `http://localhost:8000`
   - Name: `User1`
   - Room: `capacity-test`
   - Join

2. Open Browser 2: `http://localhost:8000`
   - Name: `User2`
   - Room: `capacity-test`
   - Join

**Expected:** Both join successfully, room shows "2" users

3. Open Browser 3: `http://localhost:8000`
   - Name: `User3`
   - Room: `capacity-test`
   - Try to Join

**Expected Error:**
```
Error: Room is full (max 2 participants)
Connection rejected
```

**This proves room capacity enforcement works!**

---

## PART 10: TEST CURSOR TRACKING (5 minutes)

Test the Google Docs-style cursor tracking.

### Cursor Test:

**Browser 1 (Alice):**
1. Type some text
2. Click at different positions in the editor

**Browser 2 (Bob):**
1. Watch for colored cursor appearing
2. Should see:
   - A thin colored line (Alice's cursor)
   - Label "Alice" above the cursor
   - Line color = Alice's assigned color (#FF6B6B = red)

**Verify:**
- Cursor appears in real-time (< 100ms)
- Cursor label shows correct user name
- Cursor color matches participant badge
- When Alice disconnects, cursor disappears

---

## PART 11: TEST DISCONNECT & CLEANUP (5 minutes)

Test that disconnect is handled gracefully.

### Disconnect Test:

**With Alice and Bob in `demo-room-1`:**

1. **Alice closes her browser tab**
   - Or: Click the back button
   - Or: Close browser window

**Expected in Bob's view:**
- Notification: "👋 Alice left the room" (or similar)
- Alice's participant badge disappears
- Alice's cursor disappears
- Connected Users changes from 2 to 1

**Verify metrics:**
```cmd
curl http://localhost:8000/metrics
```

Expected:
```json
{
  "active_rooms": 0,  // Room cleaned up if no users left
  "connected_clients": 0
}
```

---

## PART 12: TEST METRICS ENDPOINT (5 minutes)

Verify all metrics are working correctly.

### Metrics Test Scenarios:

**Scenario 1: Empty system**
```cmd
curl http://localhost:8000/metrics
```
Expected:
```json
{
  "instance_id": "...",
  "active_rooms": 0,
  "connected_clients": 0,
  "total_updates": 0,
  "rooms": []
}
```

**Scenario 2: Two users editing**
```cmd
# Create users in browser
# Type some text rapidly

# Check metrics
curl http://localhost:8000/metrics
```
Expected:
```json
{
  "active_rooms": 1,
  "connected_clients": 2,
  "total_updates": 5,
  "rooms": [{
    "room_id": "...",
    "client_count": 2,
    "updates_per_second": 2.5,
    "total_updates": 5
  }]
}
```

**Key Metrics to Verify:**
- `active_rooms`: Increments when first user joins, decrements when last user leaves
- `connected_clients`: Shows actual connected users
- `total_updates`: Increments with each edit
- `updates_per_second`: Tracks throughput
- `created_at`: Shows when room was created

---

## PART 13: COMPLETE TEST CHECKLIST

Check off each item:

### Basic Functionality
- [ ] Backend 1 starts successfully on port 8000
- [ ] Backend 2 starts successfully on port 8001
- [ ] Redis starts and responds to ping
- [ ] Both backends can connect to Redis

### Single-Instance Features
- [ ] Two users can join same room
- [ ] Text typed by User A appears in User B's editor
- [ ] Concurrent edits don't lose data
- [ ] Cursors are visible and move in real-time
- [ ] Participant list shows both users
- [ ] Character/word count updates correctly
- [ ] Metrics show correct room and client counts

### Multi-Instance Features
- [ ] User on Backend 1 and User on Backend 2 can share room
- [ ] Edits sync between different backend instances via Redis
- [ ] Cursors visible across instances
- [ ] Metrics on each backend reflect correct counts

### Capacity & Cleanup
- [ ] Room rejects 3rd user with error
- [ ] Disconnecting user notifies others
- [ ] Room is cleaned up when empty
- [ ] Metrics show 0 clients after all disconnect

### Advanced Features
- [ ] Cursor colors match user badges
- [ ] Cursor labels show user names
- [ ] Metrics endpoint shows "updates_per_second"
- [ ] No console errors in browser (F12 → Console)
- [ ] No errors in backend terminals

---

## TROUBLESHOOTING GUIDE

### Issue: "Connection refused" at localhost:8000

**Cause:** Backend not running

**Solution:**
1. Check Terminal 1 is still showing "Uvicorn running"
2. If terminal was closed, start backend again: `python main.py`

### Issue: "Cannot find module" error

**Cause:** Dependencies not installed

**Solution:**
```cmd
pip install -r requirements.txt
```

### Issue: Redis connection fails

**Cause:** Redis not running

**Solution:**
```cmd
# Start Redis with Docker
docker run -d -p 6379:6379 --name redis-collab redis:7-alpine

# Verify
docker ps
```

### Issue: Port 8000 already in use

**Cause:** Another process using the port

**Solution:**
```cmd
# Find process using port 8000
netstat -ano | findstr :8000

# Kill the process (replace PID)
taskkill /PID [PID] /F

# Or run backend on different port
python -c "import uvicorn; uvicorn.run('main:app', host='0.0.0.0', port=8002)"
```

### Issue: Updates not syncing between browsers

**Cause:** Redis not connected or pub/sub not working

**Solution:**
```cmd
# Check Redis is running
docker ps

# Restart Redis
docker restart redis-collab

# Restart backends
# Stop backends (Ctrl+C in terminals)
# Start them again
python main.py
```

### Issue: Cursor not showing

**Cause:** Browser JavaScript error

**Solution:**
1. Open browser Developer Tools (F12)
2. Check Console tab for errors
3. Look for messages like "Cannot read property..."
4. Refresh page (Ctrl+R)

### Issue: "Room is full" on 2nd user

**Cause:** Previous session still active

**Solution:**
1. Refresh all browser windows
2. Wait 5 seconds
3. Try joining again

---

## CLEANUP & SHUTDOWN

### When finished testing:

**In Terminal 1 (Backend 1):**
```cmd
Ctrl+C
# Backend 1 will stop
```

**In Terminal 2 (Backend 2):**
```cmd
Ctrl+C
# Backend 2 will stop
```

**In Terminal 3 (or new terminal):**
```cmd
# Stop Redis
docker stop redis-collab

# Verify it's stopped
docker ps

# Optional: Remove container completely
docker rm redis-collab
```

**Deactivate virtual environment:**
```cmd
deactivate
# Prompt should change back to normal
```

---

## 📊 SUMMARY OF EXPECTED BEHAVIOR

| Feature | Expected | How to Test |
|---------|----------|-----------|
| **Sync** | <100ms | Type in one browser, see in other |
| **Cursors** | Colored, labeled | See remote cursor move in real-time |
| **Conflicts** | No data loss | Type simultaneously, both text preserved |
| **Capacity** | Max 2 users | Try 3rd user, get error |
| **Instances** | Cross-sync via Redis | Connect different backends to same room |
| **Metrics** | Real-time stats | `curl http://localhost:8000/metrics` |
| **Disconnect** | Graceful cleanup | Close browser, others notified |

---

## 🎯 SUCCESS CRITERIA

You'll know everything is working when:

1. ✓ Both backends start without errors
2. ✓ Redis responds to ping
3. ✓ Two users can join same room
4. ✓ Typing syncs in real-time
5. ✓ Concurrent edits don't lose data
6. ✓ Cursors visible and trackable
7. ✓ 3rd user gets "Room is full" error
8. ✓ Disconnect notifies others
9. ✓ Multi-instance sync works
10. ✓ Metrics endpoint shows stats

**If all 10 items work → ✓ PROJECT IS WORKING!**

---

## 🎓 WHAT YOU'VE TESTED

After completing all steps, you've verified:

✅ **Core Collaboration**: Real-time sync works
✅ **Conflict Resolution**: CRDT prevents data loss
✅ **Multi-Instance**: Cross-instance sync via Redis
✅ **Room Management**: Capacity limits enforced
✅ **Observability**: Metrics collected
✅ **User Presence**: Cursors and notifications
✅ **Cleanup**: Graceful disconnection

This validates **ALL REQUIREMENTS** from your specification!

---

**Next: See README.md for advanced topics or DEPLOYMENT.md to deploy to production.**

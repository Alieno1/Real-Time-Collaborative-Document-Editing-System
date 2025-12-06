# Quick Start Guide

## 🚀 30-Second Setup

### Docker Compose (Recommended)

```bash
# Clone/navigate to project
cd videosdk_autorelay

# Start everything (backend + Redis + Nginx)
docker-compose up --build

# Open browser: http://localhost
```

**That's it!** The service is now running with:
- ✅ 2 backend instances
- ✅ Redis pub/sub
- ✅ Nginx load balancer

---

## 🧪 Quick Test

### Open Two Browser Windows

**Window 1:**
```
1. Go to http://localhost
2. Enter Name: "Alice"
3. Enter Room: "test-room"
4. Click "Join Room"
```

**Window 2:**
```
1. Go to http://localhost
2. Enter Name: "Bob"
3. Enter Room: "test-room"
4. Click "Join Room"
```

### See It Work
- Type in Alice's box → appears in Bob's ✓
- Bob types → appears in Alice's ✓
- See each other's colored cursors ✓
- Both users shown in sidebar ✓

---

## 🛑 Stopping

```bash
# Stop all services
docker-compose down

# Stop and remove volumes (clean slate)
docker-compose down -v
```

---

## 📊 Check Metrics

```bash
# View service metrics
curl http://localhost/metrics | jq '.'

# Example output:
{
  "instance_id": "abc123",
  "active_rooms": 1,
  "connected_clients": 2,
  "total_updates": 42,
  "rooms": [
    {
      "room_id": "test-room",
      "client_count": 2,
      "updates_per_second": 3.5,
      "total_updates": 42
    }
  ]
}
```

---

## 🔧 Local Development (No Docker)

### Prerequisites
- Python 3.11+
- Redis (local or Docker)

### Setup

```bash
# 1. Start Redis (in Docker)
docker run -d -p 6379:6379 redis:7-alpine

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start backend
python main.py
```

**Service runs at**: http://localhost:8000

---

## 🐛 Troubleshooting

| Issue | Solution |
|-------|----------|
| Connection refused | Check Redis: `docker ps \| grep redis` |
| "Room is full" | Create new room or wait for someone to leave |
| Updates not syncing | Refresh page and rejoin |
| Port 8000 in use | Change: `uvicorn.run(app, port=9000)` |

---

## 📚 Next Steps

1. **Test Multi-Instance**: Check README.md section "Testing Multi-Instance Synchronization"
2. **Understand Architecture**: See "Architecture" section in README.md
3. **Learn CRDT**: See "Conflict Resolution Strategy" in README.md
4. **Deploy to Cloud**: See "Deployment Examples" in README.md

---

## 🎯 What to Try

### Challenge 1: Concurrent Editing
- Both users type simultaneously
- Verify no data loss
- Check conflict resolution

### Challenge 2: Cross-Instance
- Connect to different backend ports (8000 and 8001)
- Edit and verify sync via Redis

### Challenge 3: Stress Test
- Type rapidly in one window
- Watch performance metrics
- Check `/metrics` endpoint for updates/sec

---

**Questions?** See README.md for comprehensive documentation.

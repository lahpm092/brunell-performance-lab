#!/bin/sh
# python with torch/mlx/sam deps; override with BRUNELL_PYTHON=/path/to/venv/bin/python
V="${BRUNELL_PYTHON:-/Users/hive/Claude Code/PerformanceLabVideo/.venv/bin/python}"
# wait for the running s07 to release the GPU
while pgrep -f "s07_masks.py skc-broadcast" > /dev/null; do sleep 10; done
echo "=== s08 pose3d ==="
"$V" s08_pose3d.py brunell-skc-goal brunell-celebration
echo "=== s07 team masks ==="
"$V" s07_masks.py tac-por tac-vcfc galaxy-debut
echo "=== s09 ball ==="
"$V" s09_ball.py skc-broadcast
echo "=== GPU QUEUE COMPLETE ==="

#!/bin/bash
# Test that Bridge.lean compiles with the fixed proof
cd /home/pranav/my_projects/veritool/Lean
lake env lean VeriTool/Bridge.lean 2>&1
echo "EXIT: $?"

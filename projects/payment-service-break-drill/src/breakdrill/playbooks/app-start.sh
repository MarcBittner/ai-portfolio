#!/bin/sh
# usage: app-start.sh STATE NAME PORT PYTHON PACKAGE_FOLDER
setsid "$4" "$5/app.py" "$1" "$3" "$2" >>"$1/$2.log" 2>&1 </dev/null &
echo $! >"$1/$2.pid"

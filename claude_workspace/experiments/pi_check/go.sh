# go.sh NAME WORDS...   one run on the Pi with the pretend robot, load and map delay beside it
cd ~/pi_test_30dec; export WS=$PWD/${W:-ws} ESP32_BIN=$PWD/esp32_new EXTRA=$PWD/extra/opt/ros/jazzy WAIT=300; n=$1; shift
(timeout 900 bash ${E:-exp3}/day_test/par.sh $PWD/$n "a 41 2 $*"; echo done) > ${n}_log 2>&1 &
sleep 3; bash watch.sh > ${n}_watch.log 2>&1; wait

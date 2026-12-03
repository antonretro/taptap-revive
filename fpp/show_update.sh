#!/bin/bash
# Puts updated files (show.tgz) over the installed show and restarts it, waiting (up to 8 min) for a
# playing song to finish so nobody's song gets cut off. Log: upload/show_update.txt
exec > /home/fpp/media/upload/show_update.txt 2>&1
for i in $(seq 1 240); do
  curl -s -m 3 http://127.0.0.1:8790/kulp/song | grep -q '"song": null\|"status": "idle"' && break
  sleep 2
done
D=/home/fpp/media/plugindata/taptap-revive
tar -xzvf /home/fpp/media/upload/show.tgz -C $D && chown -R fpp:fpp $D
systemctl restart taptap-revive-show.service; sleep 3; systemctl is-active taptap-revive-show.service; echo DONE

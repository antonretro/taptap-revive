#!/bin/bash
# Installs the show brain on an FPP controller (Kulp, Falcon/BeagleBone/Pi running FPP) as a service that
# starts on boot. Run by tools/fpp_deploy.py --install (it uploads show.tgz first). Log: upload/show_install.txt
exec > /home/fpp/media/upload/show_install.txt 2>&1
set -x
D=/home/fpp/media/plugindata/taptap-revive
mkdir -p $D
tar -xzf /home/fpp/media/upload/show.tgz -C $D
chown -R fpp:fpp $D 2>/dev/null
python3 -c "import numpy" || (apt-get update && apt-get install -y python3-numpy)
cat > /etc/systemd/system/taptap-revive-show.service <<UNIT
[Unit]
Description=TapTap Revive show brain (auto show, songs, patterns, games)
After=network-online.target fppd.service
Wants=network-online.target

[Service]
Environment=ANTON_ON_KULP=1
WorkingDirectory=$D
ExecStart=/usr/bin/python3 -u $D/tools/kulp_preview_server.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable taptap-revive-show.service
systemctl restart taptap-revive-show.service
sleep 4
systemctl is-active taptap-revive-show.service
echo DONE

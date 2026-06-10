pkg update -y && pkg upgrade -y
pkg install -y python git libxml2 libxslt libjpeg-turbo rust binutils
pip install --upgrade pip wheel setuptools
pip install -r requirements.txt
chmod +x start.sh
./start.sh
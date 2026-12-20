@echo off
cd /d "%~dp0\.."
python -u flipkart/flipkart_scan.py %*

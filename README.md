# CS456-MP2
Mini Group Project 2: Secure-by-Design & Adversarial Session Analysis

A lightweight and local inventory API using Flask and SQLite. Implements server-side session management, login session regeneration, logout and idle expiration, and Role-Based Access Control.

## Team Members
* Joseph Hecker
* Saad Ali
* Sugat Dhar Tuladhar
* Aiden Malone

## Overview

* app.py: Includes Flask API, SQLite session, and RBAC/ownership checks.
* requirements.txt: Includes Python dependencies.
* setup.sh: One-command setup + launch script for Linux/macOS.
* setup.bat: One-command setup + launch script for Windows.


## Local Setup Instructions

Server runs locally at **'http://localhost:8000'**.



### Linux / macOS Setup Instructions


```bash
chmod +x setup.sh
./setup.sh
```

* Adds execute permissions to 'setup.sh'.
* Runs setup script.


### Windows Setup Instructions


```bat
setup.bat
```


### Manual Setup Instructions


```bash
python3 -m venv .venv
source .venv/bin/activate        
pip install -r requirements.txt
python app.py
```


* Creates and activates a new local virtual environment '.venv' to isolate dependencies from system.
* Installs specified versions of Flask and Waitress.
* Runs application.


### Manual Setup Instructions (Windows)


```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```


app.py will create inventory.db and seed inventory items and test accounts on initial launch.


## Test Accounts (Pre-Seeded)


| Role | Username | Password | Seeded Items |
| :--- | :--- | :--- | :--- |
| User 1 (Standard) | 'user1' | 'user1pass' | Item 1 (Laptop), Item 2 (USB-C Cables) |
| User2 (Standard) | 'user2' | 'user2pass' | Item 3 (Camera), Item 4 (Tripod) |
| Administrator | 'admin' | 'adminpass' | Item 5 (Server keys) |


## 'curl' Verification


With server running at 'http://localhost:8000', the script will verify:
* Anonymous session creation
* Login session replacement
* Role/Ownership checks
* Logout revocation
* Post-logout rejection


```bash
curl -c anon.txt http://localhost:8000/
curl -b anon.txt -c user1.txt -H "Content-Type: application/json" -d "{\"username\":\"user1\",\"password\":\"user1pass\"}" http://localhost:8000/api/login
curl -b anon.txt http://localhost:8000/api/items
curl -b user1.txt http://localhost:8000/api/items
curl -b user1.txt http://localhost:8000/api/items/3
curl -b user1.txt http://localhost:8000/api/admin/users
curl -b user1.txt -X POST -H "Content-Type: application/json" -d "{}" http://localhost:8000/api/logout
curl -b user1.txt http://localhost:8000/api/items
```

    

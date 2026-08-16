# Sg_User_Data_Update_Tool

# ShotGrid User Update Daemon

A Python-based daemon that automatically updates ShotGrid user information in a local JSON file.

## Overview

This tool monitors ShotGrid Event Log entries for `HumanUser` changes and automatically updates a local JSON file with the latest active user information.

It helps pipeline tools access updated user data locally without repeatedly querying ShotGrid.

## Features

- Detect new user creation
- Detect user information updates
- Detect name, login and email changes
- Detect department changes
- Support multiple departments
- Detect permission group changes
- Detect user activation/deactivation
- Remove inactive users from JSON
- Maintain updated active-user data locally
- Store the last processed Event Log ID
- Resume updates after daemon restart
- Perform initial user data update

## Workflow

```text
ShotGrid
    |
    v
Event Log
    |
    v
HumanUser Event
    |
    v
Fetch Latest User Data
    |
    +--> Name
    +--> Login
    +--> Email
    +--> Department
    +--> Status
    +--> Permission Group
    |
    v
Update JSON
    |
    v
active_users.json

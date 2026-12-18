# Azure_User_Assignment.csv (not included)

This file, the Azure user-to-role assignments, is not in the public repository. It is shared with researchers on request.

## How to request it

E-mail [p20230118@hyderabad.bits-pilani.ac.in](mailto:p20230118@hyderabad.bits-pilani.ac.in) with:

- your name and affiliation;
- what you will use the file for;
- confirmation that you will use it for research only, will not share it further, and will not try to identify any user or organisation.

## Where to put it

Save the file as `data/azure/Azure_User_Assignment.csv`. It is listed in `.gitignore`, so it is not committed by mistake.

## What needs it

Only the parts that use real users need this file: the role miner (`python -m semrbac.miner`), scoring of mined roles (`python -m semrbac.evaluate`, `python -m semrbac.baselines`) and the miner tab of the demo. Without the file these stop with a message that points here. The generator still runs and only skips its comparison with real users. The role and permission data, synthetic users and most tests do not need it.

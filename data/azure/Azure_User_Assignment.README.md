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

Only the parts that use real users: the role miner (`python -m semrbac.miner`), the scoring of mined roles (`python -m semrbac.evaluate`, `python -m semrbac.baselines`) and the miner tab of the demo. Without the file these stop with a message that points here. The generator still runs and only skips its comparison with real users; the catalogue review (`python -m semrbac.annotate`) leaves out the holder counts. The role and permission data, the synthetic users and all tests do not need it.

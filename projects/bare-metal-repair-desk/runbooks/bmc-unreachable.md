# BMCUnreachable
Meaning: the management controller stopped answering. The customer's operating system is usually fine.
1. Confirm from a second host on the out-of-band network.
2. Cold reset the controller (ipmitool mc reset cold). This does not restart the server.
3. Wait for the Redfish API, then check power and sensor readings.
If it still does not answer: remote hands, and only in a window the customer agreed.

# RCA — AD Agent disconnected due to DPoP clock skew

**Incident:** Okta AD Agent service Running but Admin Console 0 of 1 connected. **Lab date:** Dec 19, 2026. **Status:** Recovery and delegated authentication verified; HA and controlled outage tests pending.

## Environment and symptoms
Windows AD domain controller, Okta AD Agent version 3.24.0, service automatic, domain service account (redacted). Agent updater was stopped; not diagnosed as the cause. User's AD credential validation via PrincipalContext returned True. TCP 443 test and HTTP root request succeeded (200); WinHTTP direct access. These establish basic reachability, not service-account token authorization. Agent startup log was successful but heartbeat/initialization failed in Agent.log.

## Exact high-value error (sanitized)
```text
Unexpected response status (400 BadRequest) for ... /oauth2/v1/token
Response from server: {"error":"invalid_dpop_proof","error_description":"The DPoP proof JWT is issued in the future."}
Could not fetch a new access token
Error sending INIT message
```
DPoP proves possession of an asymmetric key and supports sender-constrained tokens. The proof includes an issue timestamp (iat); a server can reject a proof dated beyond its acceptable window. The agent had Local CMOS Clock as time source; NTP stripchart showed roughly -34 to -29 seconds (remote-minus-local), consistent with local clock ahead. HTTP Date comparison appeared ~73 seconds but was measured with delayed manual commands, so not a reliable precise offset. The Pacific display time zone is not causal: JWT validation uses UTC epoch time. Clock skew prevented agent token acquisition, explaining disconnected status despite running service.

## Diagnostic sequence (read-only)
Elevated PowerShell on agent server. Substitute the actual org host locally.
```powershell
Get-Service *Okta* | Format-Table Status,Name,DisplayName -AutoSize
Get-CimInstance Win32_Service | Where-Object {$_.DisplayName -eq "Okta AD Agent"} |
  Select-Object Name,State,StartMode,StartName
Test-NetConnection "{oktaOrg}" -Port 443
netsh winhttp show proxy
w32tm /query /status
w32tm /query /source
Get-TimeZone
(Get-Date).ToUniversalTime().ToString("o")
w32tm /stripchart /computer:time.windows.com /dataonly /samples:5
Get-Content "C:\Program Files (x86)\Okta\Okta AD Agent\logs\Agent.log" -Tail 50
Select-String -Path "C:\Program Files (x86)\Okta\Okta AD Agent\logs\Agent.log" -Pattern "invalid_dpop_proof|issued in the future|BadRequest" | Select-Object -Last 10
```

Time check in one command block (HTTP date is only an approximate secondary check):
```powershell
$r = Invoke-WebRequest -Uri "https://{oktaOrg}" -UseBasicParsing
([DateTimeOffset]::UtcNow - [DateTimeOffset]::Parse($r.Headers["Date"])).TotalSeconds
```

## Observed lab repair
**Do not blindly run time configuration on production domain members.** Confirm FSMO/PDC emulator role, approved NTP peers, GPO and virtualization time sync with directory owners. Production members normally follow domain hierarchy; forest root PDC uses approved reliable external/internal reference. The exact following commands were used in the standalone lab; PDC role was not recorded.
```powershell
w32tm /config /manualpeerlist:"time.windows.com,0x8" /syncfromflags:manual /reliable:yes /update
Restart-Service W32Time
w32tm /resync /rediscover
w32tm /query /status
Restart-Service -DisplayName "Okta AD Agent" -Force -PassThru
```
Resync succeeded; source became time.windows.com, stratum reported 5. Okta console changed to 1 of 1 connected. Validate steady offset, polling and connectivity (one later poll timeout was observed but polling resumed). In production capture prior configuration and follow change/rollback plan; do not intentionally skew a production DC.

## Regression evidence
At 22:00:50 IST both AD Agent and user delegated-auth events succeeded; password verification followed, then Okta Verify, authorization code and Okta ID/access tokens (22:00:59). Local agent log also showed successful USER_AUTH around 08:30 Pacific. This proves actual AD password validation, not merely Okta password login. An earlier generic INVALID_CREDENTIALS failure was observed but not independently attributed.

## Correct interpretation of outage
FastPass succeeded in earlier sessions without visible AD password validation, and the user reported it worked while disconnected. That is consistent with policy allowing native passwordless. Strict time-correlated controlled outage test not captured. External Entra authentication during a controlled AD outage has not been verified. Do not call this failover to another IdP. If AD password is required and no connected agent exists, validation should fail; test explicitly with a disposable user.

## Preventive actions
- At least two connected agents per domain; patch one at a time, verify status and synthetic delegated auth.
- Monitor agent health, error categories, time offset and NTP sources; alert before drift affects tokens.
- Maintain synchronized trusted clock, avoid VM pause/restore drift; coordinate GPO/PDC hierarchy.
- Check agent update service separately; review supported version and upgrade policy.
- Keep native/external policies intentional; maintain audited break-glass access and recover using approved process.

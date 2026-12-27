# home-gateway

Personal gateway: VLESS over WebSocket inbound, outbound via VPN Gate
volunteer residential pool (JP/KR/TH/VN) with fallback groups.
Pool is refreshed and screened at container start; fail-closed to REJECT
when no residential node passes screening.

Env: `UUID`, `SUB_TOKEN`, `PORT` (default 8080), optional `PUBLIC_HOST`.
Endpoints: `/` health, `/sub?token=...` base64 subscription, `/ws` VLESS-WS.

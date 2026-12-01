# Devpost Submission Kit — QNX Global Hackathon 2026

> **Contest URL**: https://qnx.devpost.com/  
> **Strict Deadline**: **December 15, 2026 at 2:00 PM EST** (= **December 16, 2026 at 03:00 AM Beijing Time**)  
> **Prize Pool**: `$50,000 USD` across 16 cash prizes (**0% US tax withholding** — BlackBerry QNX is Canadian!)  
> **Triple-Dip Targets**:
> 1. `Developer Tooling & Host Tools` (`$4,000` 1st / `$2,000` 2nd + `$10,000` Grand Prize)
> 2. `Best Codelab or Tutorial` (`$3,500` — paste your GitHub Pages URL for `codelab/index.html`!)
> 3. `Best Use of QNX-Specific Technologies` (`$3,500` — `/proc/<pid>/as` `DCMD_PROC_TIDSTATUS` + `ChannelCreate` + `MsgSend`/`MsgReply`/`MsgSendPulse`!)

---

## 5-Minute Human Submission Checklist

1. **Push `02_qnx_hackathon_neutrinoscope/` to a public GitHub repo** (e.g. `https://github.com/NingMeiWang/neutrinoscope-qnx8`).
2. **Enable GitHub Pages** on that repo (`Settings -> Pages -> Branch: main / root`), so your standalone interactive codelab is live at `https://ningmeiwang.github.io/neutrinoscope-qnx8/codelab/` — paste this exact URL into Devpost's **Best Codelab / Tutorial URL** field!
3. **Record a 2m30s YouTube demo video (Unlisted/Public)**:
   - `0:00–0:30`: Show `qnx_agent/neutrinoscope_agent.c` (`devctl(DCMD_PROC_TIDSTATUS)` + `STATE_SEND`/`STATE_REPLY` extraction) and `Makefile.qnx`.
   - `0:30–1:30`: Run `python mcp_server/neutrinoscope_mcp.py --http --port 3382`, open `http://127.0.0.1:3382/`, switch across all 4 QNX scenarios (`Circular MsgSend Deadlock`, `RT Priority Inversion`, `ISR Pulse Queue Storm`, `Healthy ADAS`), showing the live IPC dependency graph and instant C11 remediation patches!
   - `1:30–2:00`: Click `qnx_detect_deadlocks()` and `qnx_generate_fix_patch()` in the live MCP JSON-RPC console.
   - `2:00–2:30`: Click `Open 6-Chapter Codelab`, step through the interactive chapters & knowledge check quiz!
4. **Submit on `https://qnx.devpost.com/`** selecting Primary Category `Developer Tooling & Host Tools` + Codelab URL!

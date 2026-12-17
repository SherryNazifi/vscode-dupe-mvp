# Minimal fix, line level on blind tests: v1 greedy vs v2 ddmin

Generated 2026-12-16 23:32 by `scripts/fix_transfer/l2/minimal_fix_blind_v2.py`. Predictions: `preregistration-2026-12-16-ddmin.md`. v1: `minimal-fix-blind-results.md`.
Cell = whether B's blind bug test passes with only the 1-minimal set of A's changed lines that type-checks and makes A's blind bug test pass (lines kept / changed non-test lines, type-check + test trials). Only the search differs between v1 and v2.

| Pair | Group | v1 greedy | v2 ddmin | v2 predicted | v2 = prediction | v1 = v2 |
|---|---|---|---|---|---|---|
| P05 | non_duplicate | B_passes (5/10 lines, 15 trials) | B_fails (1/10 lines, 18 trials) | B_fails | yes | DIFFERENT |
| P21 | non_duplicate | B_fails (4/15 lines, 25 trials) | B_fails (4/15 lines, 48 trials) | B_fails | yes | same |
| P35 | duplicate | B_passes (10/23 lines, 33 trials) | B_passes (1/23 lines, 21 trials) | B_passes | yes | same (other lines) |
| P18 | non_duplicate | B_fails (12/19 lines, 31 trials) | B_fails (6/19 lines, 71 trials) | B_fails | yes | same (other lines) |
| P25 | duplicate | B_passes (13/26 lines, 39 trials) | B_passes (13/26 lines, 115 trials) | B_passes | yes | same |

- v2 matches prediction: 5/5 (57%–100%, Wilson 95%)
- v2 B result equals v1: 4/5 (38%–96%, Wilson 95%)
- n = 5 pairs: read the rows, not a rate.

## Minimal lines (v2 ddmin)

- P05: `dialog.ts: +				el.style.textDecoration = 'underline';`
- P21: `agentSessions.ts: +	AgentHostClaude = SessionType.AgentHostClaude,`; `agentSessions.ts: +		case AgentSessionProviders.AgentHostClaude:`; `agentSessions.ts: +		case AgentSessionProviders.AgentHostClaude:`; `chatSessionsService.ts: +	export const AgentHostClaude = 'agent-host-claude';`
- P35: `customEditorInput.ts: -			untitledTextModel?.revert();`
- P18: `render.ts: +export function escapeXml(value: string): string {`; `render.ts: +	return value`; `render.ts: +		.replace(/</g, '&lt;')`; `render.ts: +}`; `render.ts: -	return `<string id="${prefix}_${nlsString.nlsKey.replace(/\./g, '_')}">${value}</string>`;`; `render.ts: +	return `<string id="${prefix}_${nlsString.nlsKey.replace(/\./g, '_')}">${escapeXml(value)}</string>`;`
- P25: `treeSitterCommandParser.ts: +/**`; `treeSitterCommandParser.ts: + */`; `treeSitterCommandParser.ts: +const pwshFlagEqualsRegex = /(^|\s)(-{1,2}[\w-]+)=/g;`; `treeSitterCommandParser.ts: +function maskPwshFlagEquals(commandLine: string): string {`; `treeSitterCommandParser.ts: +	return commandLine.replace(pwshFlagEqualsRegex, (_, pre, flag) => `${pre}${flag} `);`; `treeSitterCommandParser.ts: +}`; `treeSitterCommandParser.ts: +		if (languageId === TreeSitterCommandParserLanguage.PowerShell) {`; `treeSitterCommandParser.ts: +			const masked = maskPwshFlagEquals(commandLine);`; `treeSitterCommandParser.ts: +			if (masked !== commandLine) {`; `treeSitterCommandParser.ts: +				const captures = await this._queryTree(languageId, masked, '(command) @command');`; `treeSitterCommandParser.ts: +				return captures.map(e => commandLine.substring(e.node.startIndex, e.node.endIndex));`; `treeSitterCommandParser.ts: +			}`; `treeSitterCommandParser.ts: +		}`

/*---------------------------------------------------------------------------------------------
 *  L2 minimal-fix test, pair P21: test of issue A #321410 (written; the fix's own tests call the
 *  new enum members directly, which do not exist before the fix).
 *  A: the sessions filter shows `agent-host-claude` / `agent-host-codex` (the id) instead of the
 *  agent name. resolveLabel() below copies agentSessionsFilter.ts registerProviderActions (no
 *  label overrides): known provider -> getAgentSessionProviderName, else the raw id.
 *  Install at: src/vs/workbench/contrib/chat/test/browser/agentSessions/l2_P21_issueA.test.ts
 *--------------------------------------------------------------------------------------------*/

import assert from 'assert';
import { ensureNoDisposablesAreLeakedInTestSuite } from '../../../../../../base/test/common/utils.js';
import { getAgentSessionProvider, getAgentSessionProviderName } from '../../../browser/agentSessions/agentSessions.js';

function resolveLabel(id: string): string {
	const knownProvider = getAgentSessionProvider(id);
	return knownProvider ? getAgentSessionProviderName(knownProvider) : id;
}

suite('L2 P21 issue A: sessions filter shows agent id instead of name', () => {
	ensureNoDisposablesAreLeakedInTestSuite();

	test('control: Copilot CLI agent-host entry is not shown as its raw id', () => {
		assert.notStrictEqual(resolveLabel('agent-host-copilotcli'), 'agent-host-copilotcli');
	});

	test('BUG A: Claude agent-host entry shows "Claude"', () => {
		assert.strictEqual(resolveLabel('agent-host-claude'), 'Claude');
	});

	test('BUG A: Codex agent-host entry shows "Codex"', () => {
		assert.strictEqual(resolveLabel('agent-host-codex'), 'Codex');
	});
});

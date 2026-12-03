/*---------------------------------------------------------------------------------------------
 *  L2 fix-transfer test, pair P21 (non-duplicate group).
 *  Issue B #321411: "Session target picker omits agent icon for non-Copilot CLI agent host agents"
 *  (points at getAgentSessionProviderIcon, where only AgentHostCopilot is hard-coded).
 *  Expected: the picker shows the agent's own icon for non-Copilot agent-host agents.
 *
 *  At the pre-fix commit the agent host ships two non-Copilot agents, `claude` and `codex`,
 *  registered as session types `agent-host-claude` / `agent-host-codex` with no contribution icon.
 *  sessionTargetPickerActionItem._getSessionIcon() is private; iconForSessionType() below copies
 *  its lookup (known provider -> getAgentSessionProviderIcon, else contribution icon, which these
 *  registrations do not set, else Codicon.extensions).
 *  Install at: src/vs/workbench/contrib/chat/test/browser/agentSessions/l2_P21_issueB.test.ts
 *--------------------------------------------------------------------------------------------*/

import assert from 'assert';
import { Codicon } from '../../../../../../base/common/codicons.js';
import { ThemeIcon } from '../../../../../../base/common/themables.js';
import { ensureNoDisposablesAreLeakedInTestSuite } from '../../../../../../base/test/common/utils.js';
import { getAgentSessionProvider, getAgentSessionProviderIcon } from '../../../browser/agentSessions/agentSessions.js';

function iconForSessionType(type: string): ThemeIcon {
	const knownType = getAgentSessionProvider(type);
	if (knownType) {
		return getAgentSessionProviderIcon(knownType);
	}
	return Codicon.extensions; // agent-host contributions register no icon
}

suite('L2 P21 issue B: target picker icon for non-Copilot agent-host agents', () => {
	ensureNoDisposablesAreLeakedInTestSuite();

	test('control: Copilot CLI agent-host session shows the Copilot icon', () => {
		assert.strictEqual(iconForSessionType('agent-host-copilotcli').id, Codicon.copilot.id);
	});

	test('BUG: Claude agent-host session shows the Claude icon, not the generic extensions icon', () => {
		assert.strictEqual(iconForSessionType('agent-host-claude').id, Codicon.claude.id);
	});

	test('BUG: Codex agent-host session shows the Codex (OpenAI) icon, not the generic extensions icon', () => {
		assert.strictEqual(iconForSessionType('agent-host-codex').id, Codicon.openai.id);
	});
});

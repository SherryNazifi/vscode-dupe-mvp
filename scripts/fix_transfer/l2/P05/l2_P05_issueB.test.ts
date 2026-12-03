/*---------------------------------------------------------------------------------------------
 *  L2 fix-transfer test, pair P05 (non-duplicate group).
 *  Issue B #321416: in the "Enable Bypass Approvals" dialog, after "chat.permissions.default, link"
 *  the screen reader also announces internal command text ("command:workbench.action.openSettings…").
 *  Expected: only the link name and role; no command paths/IDs exposed to assistive tech.
 *
 *  Renders the dialog's real markdown (copied from chatPermissionWarnings.ts at the pre-fix commit,
 *  same trust options) with the base markdown renderer the dialog uses, and checks that no
 *  attribute a screen reader reads (title, aria-label, aria-description) contains the command URI.
 *  Install at: src/vs/base/test/browser/l2_P05_issueB.test.ts
 *--------------------------------------------------------------------------------------------*/

import assert from 'assert';
import { renderMarkdown } from '../../browser/markdownRenderer.js';
import { MarkdownString } from '../../common/htmlContent.js';
import { ensureNoDisposablesAreLeakedInTestSuite } from '../common/utils.js';

const SETTING = 'chat.permissions.default';
const DIALOG_MD = `Bypass Approvals will auto-approve all tool calls without asking for confirmation. This includes file edits, terminal commands, and external tool calls.\n\nTo make this the starting permission level for new chat sessions, change the [${SETTING}](command:workbench.action.openSettings?%5B%22${SETTING}%22%5D) setting.`;

suite('L2 P05 issue B: screen reader hears command text on settings link', () => {
	const store = ensureNoDisposablesAreLeakedInTestSuite();

	function renderLink(): HTMLAnchorElement {
		const md = new MarkdownString(DIALOG_MD, { isTrusted: { enabledCommands: ['workbench.action.openSettings'] } });
		const el = store.add(renderMarkdown(md)).element;
		const links = el.querySelectorAll('a');
		assert.strictEqual(links.length, 1, 'one link rendered');
		return links[0];
	}

	test('control: the link is rendered with its visible name and still targets the settings command', () => {
		const a = renderLink();
		assert.strictEqual(a.textContent, SETTING);
		assert.ok((a.getAttribute('data-href') ?? '').startsWith('command:workbench.action.openSettings'), 'link still opens settings');
	});

	test('BUG: no accessible attribute exposes the internal command URI', () => {
		const a = renderLink();
		for (const attr of ['title', 'aria-label', 'aria-description']) {
			const v = a.getAttribute(attr) ?? '';
			assert.ok(!v.includes('command:'), `${attr}="${v}" exposes the command URI`);
		}
	});
});

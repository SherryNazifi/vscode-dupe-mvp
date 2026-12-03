/*---------------------------------------------------------------------------------------------
 *  L2 minimal-fix test, pair P05: test of issue A #321418 (written; the fix's own test change
 *  covers B's tooltip, not A). A: in the Bypass Approvals dialog the "chat.permissions.default"
 *  link is distinguished from body text only by colour (WCAG 1.4.1). Expected: a non-colour cue.
 *  Builds the base Dialog with the dialog's real markdown as body and themed link colour, then
 *  checks the link gets an underline. Install at: src/vs/base/test/browser/l2_P05_issueA.test.ts
 *--------------------------------------------------------------------------------------------*/

import assert from 'assert';
import { renderMarkdown } from '../../browser/markdownRenderer.js';
import { Dialog } from '../../browser/ui/dialog/dialog.js';
import { unthemedButtonStyles } from '../../browser/ui/button/button.js';
import { unthemedInboxStyles } from '../../browser/ui/inputbox/inputBox.js';
import { MarkdownString } from '../../common/htmlContent.js';
import { DisposableStore } from '../../common/lifecycle.js';

const SETTING = 'chat.permissions.default';
const DIALOG_MD = `Bypass Approvals will auto-approve all tool calls without asking for confirmation.\n\nTo make this the starting permission level for new chat sessions, change the [${SETTING}](command:workbench.action.openSettings?%5B%22${SETTING}%22%5D) setting.`;

suite('L2 P05 issue A: dialog link distinguished only by colour', () => {
	const store = new DisposableStore();
	teardown(() => store.clear());

	function openDialogLink(): HTMLAnchorElement {
		const container = document.createElement('div');
		const md = new MarkdownString(DIALOG_MD, { isTrusted: { enabledCommands: ['workbench.action.openSettings'] } });
		store.add(new Dialog(container, 'Enable Bypass Approvals?', ['Enable', 'Cancel'], {
			renderBody: body => { body.appendChild(store.add(renderMarkdown(md)).element); },
			buttonStyles: unthemedButtonStyles,
			checkboxStyles: {} as any,
			inputBoxStyles: unthemedInboxStyles,
			dialogStyles: {
				dialogForeground: undefined, dialogBackground: undefined, dialogShadow: undefined, dialogBorder: undefined,
				errorIconForeground: undefined, warningIconForeground: undefined, infoIconForeground: undefined,
				textLinkForeground: '#3794ff',
			},
		}));
		const links = container.querySelectorAll('a');
		assert.strictEqual(links.length, 1, 'one link in the dialog');
		return links[0];
	}

	test('control: the dialog colours the link (the styling loop reaches it)', () => {
		assert.strictEqual(openDialogLink().style.color, 'rgb(55, 148, 255)');
	});

	test('BUG A: the link has a non-colour cue (underline)', () => {
		assert.strictEqual(openDialogLink().style.textDecoration, 'underline');
	});
});

/*---------------------------------------------------------------------------------------------
 *  L2 negative-control test, pair P40 (non-duplicate group; blind review: does_not_transfer).
 *  Issue B #324018: "In progress animation sometimes doesn't show in sessions list" — while a
 *  session runs, the spinner has `monaco-pixel-spinner-paused` set although it should not.
 *
 *  Mechanism tested (found by reading the pre-fix code, not stated in B): SessionStatusIcon builds
 *  the spinner detached and pauseCSSAnimationsWhenHidden adds the paused class at once. If the
 *  IntersectionObserver's first callback runs while the row is still detached, the element is
 *  unobserved and the paused class is never removed, even after the row is shown.
 *  Control: same icon rendered into an attached, visible container un-pauses (shows the observer
 *  works in this test window).
 *  Install at: src/vs/sessions/test/browser/l2_P40_issueB.test.ts
 *--------------------------------------------------------------------------------------------*/

import assert from 'assert';
import { Event } from '../../../base/common/event.js';
import { DisposableStore } from '../../../base/common/lifecycle.js';
import { SessionStatusIcon } from '../../browser/sessionStatusIcon.js';
import { SessionStatus } from '../../services/sessions/common/session.js';

const PAUSED = 'monaco-pixel-spinner-paused';
const frames = () => new Promise<void>(r => setTimeout(r, 300));

suite('L2 P40 issue B: in-progress spinner stays paused', () => {
	const store = new DisposableStore();
	teardown(() => store.clear());

	function makeIcon(container: HTMLElement): SessionStatusIcon {
		const accessibility = { isMotionReduced: () => false, onDidChangeReducedMotion: Event.None };
		const listModel = { getStatusIcon: () => { throw new Error('not used for the spinner'); } };
		return store.add(new SessionStatusIcon(container, accessibility as any, listModel as any));
	}

	function visibleContainer(): HTMLElement {
		const c = document.createElement('div');
		c.style.cssText = 'position:fixed;top:0;left:0;width:20px;height:20px;';
		return c;
	}

	function spinnerIn(container: HTMLElement): HTMLElement {
		const s = container.querySelector<HTMLElement>('.monaco-pixel-spinner');
		assert.ok(s, 'spinner rendered for an in-progress session');
		return s;
	}

	test('control: spinner rendered into a visible row is not paused', async () => {
		const c = visibleContainer();
		document.body.appendChild(c);
		store.add({ dispose: () => c.remove() });
		makeIcon(c).setStatus(SessionStatus.InProgress, false, false);
		await frames();
		assert.strictEqual(spinnerIn(c).classList.contains(PAUSED), false);
	});

	test('BUG: spinner rendered while the row is detached is not paused once the row is shown', async () => {
		const c = visibleContainer();
		makeIcon(c).setStatus(SessionStatus.InProgress, false, false);
		await frames();                       // observer's first callback runs while detached
		document.body.appendChild(c);          // row becomes visible
		store.add({ dispose: () => c.remove() });
		await frames();
		assert.strictEqual(spinnerIn(c).classList.contains(PAUSED), false, 'running session shows a paused spinner');
	});
});

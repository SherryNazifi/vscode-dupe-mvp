/*---------------------------------------------------------------------------------------------
 *  L2 minimal-fix test, pair P41: test of issue A #319414 (written; the fix's own tests call the new shouldShowQuotaExceededDialog helper, which does not exist before the fix).
 *  Issue A #319414: "VSCode won't let me rename a variable" — press F2; a pop-up shows and the
 *  rename action is cancelled. Expected: I can rename. (A does not name the pop-up; the fix's
 *  commit message identifies it as the Copilot quota dialog on the automatic F2 trigger.)
 *
 *  Drives the real provideNewSymbolNames() path (not the helper the fix added), so it can run
 *  unchanged on the commit before A's fix and after it.
 *  Install at: extensions/copilot/src/extension/renameSuggestions/test/node/l2_P41_issueA.spec.tsx
 *  Assumption: paid user with automatic rename suggestions on (for free/no-auth users the
 *  automatic trigger is disabled, so B's symptom cannot arise from it).
 *--------------------------------------------------------------------------------------------*/

import { expect, suite, test, vi } from 'vitest';
import { ChatFetchResponseType } from '../../../../platform/chat/common/commonTypes';
import { createTextDocumentData } from '../../../../util/common/test/shims/textDocument';
import { CancellationToken } from '../../../../util/vs/base/common/cancellation';
import { URI } from '../../../../util/vs/base/common/uri';
import { NewSymbolNameTriggerKind, Range } from '../../../../vscodeTypes';
import { RenameSuggestionsProvider } from '../../node/renameSuggestionsProvider';

function makeProvider(fetchType: ChatFetchResponseType) {
	const showQuotaExceededDialog = vi.fn(async () => { });
	const makeChatRequest = vi.fn(async () => ({ type: fetchType, reason: 'quota', requestId: 'r', serverRequestId: undefined }));
	const noop = new Proxy({}, { get: () => () => { } });
	const provider = new (RenameSuggestionsProvider as any)(
		{},                                                              // IInstantiationService (unused: prompt stubbed below)
		{ isCopilotIgnored: async () => false },                         // IIgnoreService
		noop,                                                            // ITelemetryService
		{ getConfig: () => true },                                       // IConfigurationService: automatic rename suggestions on
		{ getChatEndpoint: async () => ({ makeChatRequest }) },          // IEndpointProvider
		{ isInSimulationTests: true },                                   // ISimulationTestContext: no 250 ms delay
		{ copilotToken: { isFreeUser: false, isNoAuthUser: false } },    // IAuthenticationService: paid user
		{ showQuotaExceededDialog },                                     // INotificationService
		{ startInteraction: () => { } },                                 // IInteractionService
	) as RenameSuggestionsProvider;
	(provider as any)._computePrompt = async () => ({ messages: [], tokenCount: 0 });
	return { provider, showQuotaExceededDialog, makeChatRequest };
}

const doc = createTextDocumentData(URI.file('/tmp/a.ts'), 'const fooBar = 1;\n', 'typescript').document;
const range = new Range(0, 6, 0, 12);

suite('L2 P41 issue A: F2 rename cancelled by a pop-up', () => {
	test('control: manual invoke with quota exceeded reaches the dialog code path', async () => {
		const { provider, showQuotaExceededDialog, makeChatRequest } = makeProvider(ChatFetchResponseType.QuotaExceeded);
		await provider.provideNewSymbolNames(doc, range, NewSymbolNameTriggerKind.Invoke, CancellationToken.None);
		expect(makeChatRequest).toHaveBeenCalledTimes(1);
		expect(showQuotaExceededDialog).toHaveBeenCalledTimes(1);
	});

	test('BUG A: pressing F2 (automatic trigger) must not open a pop-up that cancels the rename', async () => {
		const { provider, showQuotaExceededDialog, makeChatRequest } = makeProvider(ChatFetchResponseType.QuotaExceeded);
		await provider.provideNewSymbolNames(doc, range, NewSymbolNameTriggerKind.Automatic, CancellationToken.None);
		expect(makeChatRequest).toHaveBeenCalledTimes(1);           // the request was really made
		expect(showQuotaExceededDialog).not.toHaveBeenCalled();     // ...but no dialog steals focus from the rename widget
	});
});

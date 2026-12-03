/*---------------------------------------------------------------------------------------------
 *  L2 negative-control test, pair P29 (non-duplicate group; blind review: does_not_transfer).
 *  Issue B #325643: "[Error] [GitHub.copilot-chat] unhandlederror-An unexpected error occurred:
 *  {"type":"networkError","reason":"Please check your fire..." — stack: errors.ts fromUnknown <-
 *  xtabProvider mapChatFetcherErrorToNoNextEditReason. A network failure in next-edit suggestions
 *  escapes as an unhandled error. Expected behaviour taken from B's own later fix (da2fa51, "don't
 *  report NES fetch failures as unexpected errors (fixes #325643)"): getNextEdit must not reject.
 *
 *  Harness copied from nextEditProviderCaching.spec.ts at the pre-fix commit; the stateless
 *  provider returns the real mapping of a NetworkError fetch result.
 *  Install at: extensions/copilot/src/extension/inlineEdits/test/node/l2_P29_issueB.spec.ts
 *--------------------------------------------------------------------------------------------*/

import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { ChatFetchResponseType } from '../../../../platform/chat/common/commonTypes';
import { IConfigurationService } from '../../../../platform/configuration/common/configurationService';
import { DefaultsOnlyConfigurationService } from '../../../../platform/configuration/common/defaultsOnlyConfigurationService';
import { IGitExtensionService } from '../../../../platform/git/common/gitExtensionService';
import { NullGitExtensionService } from '../../../../platform/git/common/nullGitExtensionService';
import { DocumentId } from '../../../../platform/inlineEdits/common/dataTypes/documentId';
import { InlineEditRequestLogContext } from '../../../../platform/inlineEdits/common/inlineEditLogContext';
import { ObservableGit } from '../../../../platform/inlineEdits/common/observableGit';
import { MutableObservableWorkspace } from '../../../../platform/inlineEdits/common/observableWorkspace';
import { IStatelessNextEditProvider, NoNextEditReason, StatelessNextEditRequest, StatelessNextEditTelemetryBuilder, WithStatelessProviderTelemetry } from '../../../../platform/inlineEdits/common/statelessNextEditProvider';
import { NesHistoryContextProvider } from '../../../../platform/inlineEdits/common/workspaceEditTracker/nesHistoryContextProvider';
import { NesXtabHistoryTracker } from '../../../../platform/inlineEdits/common/workspaceEditTracker/nesXtabHistoryTracker';
import { ILogService, LogServiceImpl } from '../../../../platform/log/common/logService';
import { IRequestLogger } from '../../../../platform/requestLogger/common/requestLogger';
import { NullRequestLogger } from '../../../../platform/requestLogger/node/nullRequestLogger';
import { ISnippyService, NullSnippyService } from '../../../../platform/snippy/common/snippyService';
import { IExperimentationService, NullExperimentationService } from '../../../../platform/telemetry/common/nullExperimentationService';
import { mockNotebookService } from '../../../../platform/test/common/testNotebookService';
import { TestWorkspaceService } from '../../../../platform/test/node/testWorkspaceService';
import { IWorkspaceService } from '../../../../platform/workspace/common/workspaceService';
import { Result } from '../../../../util/common/result';
import { CancellationToken } from '../../../../util/vs/base/common/cancellation';
import { DisposableStore } from '../../../../util/vs/base/common/lifecycle';
import { URI } from '../../../../util/vs/base/common/uri';
import { generateUuid } from '../../../../util/vs/base/common/uuid';
import { OffsetRange } from '../../../../util/vs/editor/common/core/ranges/offsetRange';
import { mapChatFetcherErrorToNoNextEditReason } from '../../../xtab/node/xtabProvider';
import { NESInlineCompletionContext, NextEditProvider } from '../../node/nextEditProvider';
import { NextEditProviderTelemetryBuilder } from '../../node/nextEditProviderTelemetry';

describe('L2 P29 issue B: NES network error escapes as unhandled error', () => {
	let configService: IConfigurationService;
	let snippyService: ISnippyService;
	let gitExtensionService: IGitExtensionService;
	let logService: ILogService;
	let expService: IExperimentationService;
	let disposableStore: DisposableStore;
	let workspaceService: IWorkspaceService;
	let requestLogger: IRequestLogger;
	beforeAll(() => {
		disposableStore = new DisposableStore();
		workspaceService = disposableStore.add(new TestWorkspaceService());
		configService = new DefaultsOnlyConfigurationService();
		snippyService = new NullSnippyService();
		gitExtensionService = new NullGitExtensionService();
		logService = new LogServiceImpl([]);
		expService = new NullExperimentationService();
		requestLogger = new NullRequestLogger();
	});
	afterAll(() => disposableStore.dispose());

	function provider(makeReason: (request: StatelessNextEditRequest) => NoNextEditReason): IStatelessNextEditProvider {
		return {
			ID: 'TestNextEditProvider',
			// eslint-disable-next-line require-yield
			provideNextEdit: async function* (request: StatelessNextEditRequest) {
				const telemetryBuilder = new StatelessNextEditTelemetryBuilder(request.headerRequestId);
				const reason = makeReason(request);
				return new WithStatelessProviderTelemetry(reason, telemetryBuilder.build(Result.error(reason)));
			}
		};
	}

	async function getNextEdit(stateless: IStatelessNextEditProvider) {
		const obsWorkspace = new MutableObservableWorkspace();
		const obsGit = new ObservableGit(gitExtensionService);
		const nes = new NextEditProvider(obsWorkspace, stateless, new NesHistoryContextProvider(obsWorkspace, obsGit), new NesXtabHistoryTracker(obsWorkspace, undefined, configService, expService), undefined, configService, snippyService, logService, expService, requestLogger);
		const doc = obsWorkspace.addDocument({ id: DocumentId.create(URI.file('/test/test.ts').toString()), initialValue: 'const a = 1;\n' });
		doc.setSelection([new OffsetRange(1, 1)], undefined);
		const context: NESInlineCompletionContext = { triggerKind: 1, selectedCompletionInfo: undefined, requestUuid: generateUuid(), requestIssuedDateTime: Date.now(), earliestShownDateTime: Date.now(), enforceCacheDelay: false };
		const logContext = new InlineEditRequestLogContext(doc.id.toString(), 1, context);
		const tb = new NextEditProviderTelemetryBuilder(gitExtensionService, mockNotebookService, workspaceService, nes.ID, doc);
		try {
			return await nes.getNextEdit(doc.id, context, logContext, CancellationToken.None, tb.nesBuilder);
		} finally {
			tb.dispose();
			nes.dispose();
		}
	}

	it('control: a provider with no suggestion resolves without an error', async () => {
		await expect(getNextEdit(provider(r => new NoNextEditReason.NoSuggestions(r.documentBeforeEdits, undefined)))).resolves.toBeDefined();
	});

	it('BUG: a network error (firewall/proxy) does not escape getNextEdit as an unexpected error', async () => {
		const networkError = mapChatFetcherErrorToNoNextEditReason({
			type: ChatFetchResponseType.NetworkError,
			reason: 'Please check your firewall rules and network connection then try again. Error Code: net::ERR_CONNECTION_RESET.',
			requestId: 'req-1',
			serverRequestId: undefined,
		});
		expect(networkError).toBeInstanceOf(NoNextEditReason.FetchFailure); // B's stack: mapChatFetcherErrorToNoNextEditReason
		await expect(getNextEdit(provider(() => networkError))).resolves.toBeDefined();
	});
});

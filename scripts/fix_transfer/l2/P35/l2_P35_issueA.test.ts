/*---------------------------------------------------------------------------------------------
 *  L2 minimal-fix test, pair P35: test of issue A #315243 (written, behaviour of A's report).
 *  Issue A #315243: "Invoking Markdown: Toggle Preview View irretrievably deletes unsaved source".
 *  Untitled markdown tab, write text with a unique string, invoke Toggle Preview (Ctrl+Shift+V);
 *  empty preview; the source text is gone (no trace in History or Backup). Expected: text kept.
 *
 *  Path (checked at the pre-fix commit): Ctrl+Shift+V = markdown.togglePreview ->
 *  reopenActiveEditorWith('vscode.markdown.preview.editor') -> CustomEditorInput.create() for the
 *  untitled resource. The markdown preview is a custom *text* editor, so it reads that same
 *  untitled text model. The test drives CustomEditorInput.create() on a dirty untitled markdown
 *  model and checks the model still holds the user's text afterwards.
 *  Not covered: the extension-host round trip and the webview rendering.
 *  Install at: src/vs/workbench/contrib/customEditor/test/browser/l2_P35_issueA.test.ts
 *--------------------------------------------------------------------------------------------*/

import assert from 'assert';
import { DisposableStore } from '../../../../../base/common/lifecycle.js';
import { workbenchInstantiationService, TestServiceAccessor } from '../../../../test/browser/workbenchTestServices.js';
import { UntitledTextEditorService } from '../../../../services/untitled/common/untitledTextEditorService.js';
import { IWebviewService } from '../../../webview/browser/webview.js';
import { IWebviewWorkbenchService } from '../../../webviewPanel/browser/webviewWorkbenchService.js';
import { ICustomEditorService } from '../../common/customEditor.js';
import { CustomEditorInput } from '../../browser/customEditorInput.js';

const TEXT = '# Draft\n\nunique-string-315243 should survive Toggle Preview.';

suite('L2 P35 issue A: Toggle Preview View deletes unsaved source', () => {
	const disposables = new DisposableStore();

	teardown(() => disposables.clear());

	async function openPreviewOnDirtyUntitled() {
		const instantiationService = workbenchInstantiationService(undefined, disposables);
		const accessor = instantiationService.createInstance(TestServiceAccessor);
		disposables.add(accessor.untitledTextEditorService as UntitledTextEditorService);
		instantiationService.stub(IWebviewService, { createWebviewOverlay: () => ({ dispose() { } }) } as any);
		instantiationService.stub(IWebviewWorkbenchService, {} as any);
		instantiationService.stub(ICustomEditorService, {} as any);

		// Steps 1-3: new untitled file, language markdown, type text, do not save.
		const model = disposables.add(accessor.untitledTextEditorService.create({ languageId: 'markdown' }));
		await model.resolve();
		model.textEditorModel!.setValue(TEXT);
		assert.ok(model.isDirty(), 'setup: untitled model is dirty');

		// Step 4: Ctrl+Shift+V -> reopen with the markdown preview custom editor.
		const input = disposables.add(CustomEditorInput.create(instantiationService, {
			resource: model.resource,
			viewType: 'vscode.markdown.preview.editor',
			webviewTitle: undefined,
			preferredName: undefined,
			iconPath: undefined,
		}, undefined) as CustomEditorInput);
		return { model, input };
	}

	test('control: the custom editor input was created for this untitled model and captured its text', async () => {
		const { input } = await openPreviewOnDirtyUntitled();
		assert.strictEqual(input.untitledDocumentData?.toString(), TEXT);
	});

	test('BUG A: after Toggle Preview View the untitled document still holds the user\'s text', async () => {
		const { model } = await openPreviewOnDirtyUntitled();
		assert.strictEqual(model.textEditorModel?.getValue(), TEXT);
		assert.ok(model.isDirty(), 'still dirty (unsaved work kept)');
	});
});

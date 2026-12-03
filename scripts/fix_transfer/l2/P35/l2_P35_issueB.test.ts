/*---------------------------------------------------------------------------------------------
 *  L2 fix-transfer test, pair P35 (duplicate group).
 *  Issue B #316132: "Markdown preview causes loss of work for unsaved files". New untitled file,
 *  language Markdown, type text, press Ctrl+Shift+V -> blank preview; back in the source the
 *  file is empty. Expected: the unsaved text survives.
 *
 *  Path (checked at the pre-fix commit): Ctrl+Shift+V = markdown.togglePreview ->
 *  reopenActiveEditorWith('vscode.markdown.preview.editor') -> CustomEditorInput.create() for the
 *  untitled resource. The markdown preview is a custom *text* editor, so it reads that same
 *  untitled text model. The test drives CustomEditorInput.create() on a dirty untitled markdown
 *  model and checks the model still holds the user's text afterwards.
 *  Not covered: the extension-host round trip and the webview rendering.
 *  Install at: src/vs/workbench/contrib/customEditor/test/browser/l2_P35_issueB.test.ts
 *--------------------------------------------------------------------------------------------*/

import assert from 'assert';
import { DisposableStore } from '../../../../../base/common/lifecycle.js';
import { workbenchInstantiationService, TestServiceAccessor } from '../../../../test/browser/workbenchTestServices.js';
import { UntitledTextEditorService } from '../../../../services/untitled/common/untitledTextEditorService.js';
import { IWebviewService } from '../../../webview/browser/webview.js';
import { IWebviewWorkbenchService } from '../../../webviewPanel/browser/webviewWorkbenchService.js';
import { ICustomEditorService } from '../../common/customEditor.js';
import { CustomEditorInput } from '../../browser/customEditorInput.js';

const TEXT = '# My unsaved notes\n\nDo not lose this.';

suite('L2 P35 issue B: markdown preview on unsaved untitled file loses the text', () => {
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

	test('BUG: after opening the preview the untitled document still holds the user\'s text', async () => {
		const { model } = await openPreviewOnDirtyUntitled();
		assert.strictEqual(model.textEditorModel?.getValue(), TEXT);
		assert.ok(model.isDirty(), 'still dirty (unsaved work kept)');
	});
});

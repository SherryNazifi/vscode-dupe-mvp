# Fix-transfer blind review sheet

Read-only rendering of `review-fix-transfer-blind.jsonl`.

**Question:** would issue A's fix, applied as-is, make issue B's reported problem go away?

Read in order: issue B → fix → issue A. Issue and PR references are shown as `#[ref]`.

---

## P01

### Issue B

```text
Windows + Git Bash: Running 4 sub-agents in parallel causes exit code 130/256 (reproducible on GPT-5.2/5.3)

- VS Code Version: 1.109.5 (Stable)
- OS Version: Windows 11 (build 26200.7840)

1. Set default integrated terminal profile to Git Bash (Git for Windows 2.32.0).
2. Open Agent mode with GitHub Copilot Chat (0.37.9), select GPT-5.2 or GPT-5.3.
3. Start 4 sub-agents simultaneously (parallel execution).
4. Let each sub-agent run terminal commands (run in terminal) for a few minutes.
5. Observe intermittent terminal failures: exit code 130 appears first, then exit code 256 may also appear; sub-agent workflows become unstable or stall.
6. Repeat the same scenario with GPT-5 mini and compare behavior.

Expected:
- Terminal execution remains stable with 4 parallel sub-agents.
- No intermittent exit code 130/256 under normal operation.

Actual:
- On GPT-5.2 / GPT-5.3, exit code 130 occurs intermittently, followed by 256 in some runs.
- On GPT-5 mini, this issue is not reproduced in the same setup.
```

### Fix (pull request)

**improve terminal subagent experience**

```text
fixes #[ref]
fixes #[ref]

Add `get_terminal_output`, `send_to_terminal`, and `kill_terminal` to the execution subagent's available tools, and instruct it to prefer `mode="sync"` to avoid orphaned background terminals.
```

`extensions/copilot/src/extension/prompt/node/executionSubagentToolCallingLoop.ts` (modified, +3/-0)

```diff
@@ -120,6 +120,9 @@ export class ExecutionSubagentToolCallingLoop extends ToolCallingLoop<IExecution
 
 		const allowedExecutionTools = new Set([
 			ToolName.CoreRunInTerminal,
+			ToolName.CoreGetTerminalOutput,
+			ToolName.CoreSendToTerminal,
+			ToolName.CoreKillTerminal,
 		]);
 
 		return allTools.filter(tool => allowedExecutionTools.has(tool.name as ToolName));
```

`extensions/copilot/src/extension/prompts/node/agent/executionSubagentPrompt.tsx` (modified, +2/-0)

```diff
@@ -36,6 +36,8 @@ export class ExecutionSubagentPrompt extends PromptElement<ExecutionSubagentProm
 					You will be given a description of a task, and potentially some commands to run, but you can adapt the commands as necessary to complete the task.<br />
 					For example, if you are asked to `make` a project but there is no Makefile, you might instead run "cmake . && make" to successfully build the code. <br />
 					<br />
+					Always use mode="sync" when calling run_in_terminal. Use a generous timeout (e.g. 30000ms or more) so commands have time to finish. Do NOT use mode="async" — you must wait for each command to complete before proceeding. If a sync command times out, use get_terminal_output to check its status, send_to_terminal if it needs input, or kill_terminal to stop it.<br />
+					<br />
 					<SafetyRules />
 					<br />
 					Once you have finished, return a message with ONLY: the &lt;final_answer&gt; tag to provide a compact summary of each command that was run.<br />
```

`extensions/copilot/src/extension/tools/common/toolDeferralService.ts` (modified, +2/-0)

```diff
@@ -16,6 +16,8 @@ const additionalNonDeferredToolNames = new Set<string>([
 	// Core tools provided by VS Code (not registered via ToolRegistry.registerTool)
 	ToolName.CoreRunInTerminal,
 	ToolName.CoreGetTerminalOutput,
+	ToolName.CoreSendToTerminal,
+	ToolName.CoreKillTerminal,
 	ToolName.CoreRunSubagent,
 	ToolName.CoreRunTest,
 	ToolName.CoreAskQuestions,
```

`extensions/copilot/src/extension/tools/common/toolNames.ts` (modified, +4/-0)

```diff
@@ -54,6 +54,8 @@ export enum ToolName {
 	CoreManageTodoList = 'manage_todo_list',
 	CoreRunInTerminal = 'run_in_terminal',
 	CoreGetTerminalOutput = 'get_terminal_output',
+	CoreSendToTerminal = 'send_to_terminal',
+	CoreKillTerminal = 'kill_terminal',
 	CoreTerminalSelection = 'terminal_selection',
 	CoreTerminalLastCommand = 'terminal_last_command',
 	CoreCreateAndRunTask = 'create_and_run_task',
@@ -194,6 +196,8 @@ export const toolCategories: Record<ToolName, ToolCategory> = {
 	[ToolName.CoreRunInTerminal]: ToolCategory.Core,
 	[ToolName.ListDirectory]: ToolCategory.Core,
 	[ToolName.CoreGetTerminalOutput]: ToolCategory.Core,
+	[ToolName.CoreSendToTerminal]: ToolCategory.Core,
+	[ToolName.CoreKillTerminal]: ToolCategory.Core,
 	[ToolName.CoreManageTodoList]: ToolCategory.Core,
 	[ToolName.MultiReplaceString]: ToolCategory.Core,
 	[ToolName.FindFiles]: ToolCategory.Core,
```

### Issue A

```text
Terminal commands in parallel subagents interrupt each other

- Set up a scenario with subagents running non-bg terminal commands at the same time
- Sometimes, but not always, a command from one interrupts one from another subagent

The problem is probably that subagents are all using the same sessionResource: https://github.com/microsoft/vscode/blob/a42fcb866056f55072c995b275e3b11dcdad4ac5/src/vs/workbench/contrib/chat/common/tools/builtinTools/runSubagentTool.ts#L237

@Tyriar am I breaking an assumption in the terminal tool about a particular session running commands synchronously? Is there a way to fix it besides making up a new unique session id for subagents?

It's also interesting that sometimes they get unique terminals
```

---

## P02

### Issue B

```text
Terminal output cut off

Testing #[ref]
```

### Fix (pull request)

**Fix terminal output last line clipping in chat terminal tool progress**

```text
fix #[ref]

The scrollable viewport height was constrained by `_outputBody.clientHeight`, which races with xterm's async rendering — returning a stale pre-render size that clips the last line. Remove that constraint and use the line-count-based height directly. Also remove the +1 buffer row workaround (which was overcompensating and showing the next prompt) and bump bottom padding from 1px to 3px for sub-pixel rounding safety.

<img width="594" height="232" alt="Screenshot 2026-04-09 at 2 00 24 PM" src="https://github.com/user-attachments/assets/9d86ef40-5846-487f-aefd-02e87f58835a" />
```

`src/vs/workbench/contrib/chat/browser/widget/chatContentParts/media/chatTerminalToolProgressPart.css` (modified, +1/-1)

```diff
@@ -177,7 +177,7 @@ div.chat-terminal-content-part.progress-step > div.chat-terminal-output-containe
 	background: inherit;
 }
 .chat-terminal-output-body {
-	padding: 5px 0px 1px;
+	padding: 5px 0px 3px;
 	max-width: 100%;
 	box-sizing: border-box;
 	min-height: 0;
```

`src/vs/workbench/contrib/chat/browser/widget/chatContentParts/toolInvocationParts/chatTerminalToolProgressPart.ts` (modified, +9/-7)

```diff
@@ -1469,13 +1469,17 @@ class ChatTerminalToolOutputSection extends Disposable {
 		const scrollableDomNode = this._scrollableContainer.getDomNode();
 		const rowHeight = this._computeRowHeightPx();
 		const padding = this._getOutputPadding();
-		const minHeight = rowHeight * MIN_OUTPUT_ROWS + padding;
 		const maxHeight = rowHeight * MAX_OUTPUT_ROWS + padding;
 		const contentHeight = this._getOutputContentHeight(lineCount, rowHeight, padding);
 		const clampedHeight = Math.min(contentHeight, maxHeight);
-		const measuredBodyHeight = Math.max(this._outputBody.clientHeight, minHeight);
-		const appliedHeight = Math.min(clampedHeight, measuredBodyHeight);
-		scrollableDomNode.style.height = appliedHeight < maxHeight ? `${appliedHeight}px` : '';
+		// Use the line-count-based calculation directly rather than constraining by
+		// _outputBody.clientHeight. The DOM measurement races with xterm's async
+		// rendering — when new lines arrive, clientHeight reflects the stale
+		// (pre-render) size, causing the viewport to be too short and clipping the
+		// last line. The calculated height still has enough headroom because it
+		// includes the output padding and may round slightly differently from
+		// xterm's actual rendered cell height.
+		scrollableDomNode.style.height = clampedHeight < maxHeight ? `${clampedHeight}px` : '';
 		this._scrollableContainer.scanDomNode();
 	}
 
@@ -1502,9 +1506,7 @@ class ChatTerminalToolOutputSection extends Disposable {
 
 	private _getOutputContentHeight(lineCount: number, rowHeight: number, padding: number): number {
 		const contentRows = Math.max(lineCount, MIN_OUTPUT_ROWS);
-		// Always add an extra row for buffer space to prevent the last line from being cut off during streaming
-		const adjustedRows = contentRows + 1;
-		return (adjustedRows * rowHeight) + padding;
+		return (contentRows * rowHeight) + padding;
 	}
 
 	private _getOutputPadding(): number {
```

### Issue A

```text
Terminal output clipping

the last line is not rendered properly
```

---

## P03

### Issue B

```text
Terminal IntelliSense Suggestions shows suggestions based on local path when connected to a remote machine using SSH

Steps: 
- Connect to remote machine (running Ubuntu 24.04 and bash 5.2.21) by SSH.
- Open the terminal.
- Type an absolute path. The terminal shows path suggestions based on local machine's files and directories, not remote machine.

I want to know if this is intentional or a bug?

Remote OS version: Linux x64 6.14.0-24-generic
```

### Fix (pull request)

**fix remote terminal suggest**

```text
fix part of #[ref]
fix #[ref]

File completions weren't working in WSL (and other remote environments) because when creating URIs for absolute paths, tilde paths (~), and $CDPATH entries, the code was using URI.file() which always creates a file:// URI pointing to the local host filesystem.

For example, when typing /home/user in a WSL terminal:

Before: `URI.file('/home/user')` → `file:///home/user` → queries local Windows host
After: `createUriFromLocalPath(cwd, '/home/user')` → `vscode-remote://wsl+Ubuntu/home/user` → queries remote WSL filesystem
Added a helper function `createUriFromLocalPath` that:

For local file:// URIs: Uses `URI.file(path)` to handle Windows path normalization
For remote URIs: Uses `cwd.with({ path })` to preserve the scheme and authority
```

`src/vs/workbench/contrib/terminalContrib/suggest/browser/terminalCompletionService.ts` (modified, +26/-5)

```diff
@@ -339,6 +339,15 @@ export class TerminalCompletionService extends Disposable implements ITerminalCo
 							return undefined;
 						}
 					}
+				} else {
+					// `./` by itself means the current directory, use cwd directly to avoid
+					// trailing slash issues with URI.joinPath on some remote file systems.
+					try {
+						await this._fileService.stat(cwd);
+						lastWordFolderResource = cwd;
+					} catch {
+						return undefined;
+					}
 				}
 			}
 
@@ -368,7 +377,7 @@ export class TerminalCompletionService extends Disposable implements ITerminalCo
 			case 'tilde': {
 				const home = this._getHomeDir(useWindowsStylePath, capabilities);
 				if (home) {
-					lastWordFolderResource = URI.joinPath(URI.file(home), lastWordFolder.slice(1).replaceAll('\\ ', ' '));
+					lastWordFolderResource = URI.joinPath(createUriFromLocalPath(cwd, home), lastWordFolder.slice(1).replaceAll('\\ ', ' '));
 				}
 				if (!lastWordFolderResource) {
 					// Use less strong wording here as it's not as strong of a concept on Windows
@@ -381,9 +390,9 @@ export class TerminalCompletionService extends Disposable implements ITerminalCo
 			}
 			case 'absolute': {
 				if (shellType === WindowsShellType.GitBash) {
-					lastWordFolderResource = URI.file(gitBashToWindowsPath(lastWordFolder, this._processEnv.SystemDrive));
+					lastWordFolderResource = createUriFromLocalPath(cwd, gitBashToWindowsPath(lastWordFolder, this._processEnv.SystemDrive));
 				} else {
-					lastWordFolderResource = URI.file(lastWordFolder.replaceAll('\\ ', ' '));
+					lastWordFolderResource = createUriFromLocalPath(cwd, lastWordFolder.replaceAll('\\ ', ' '));
 				}
 				break;
 			}
@@ -549,7 +558,7 @@ export class TerminalCompletionService extends Disposable implements ITerminalCo
 						const cdPathEntries = cdPath.split(useWindowsStylePath ? ';' : ':');
 						for (const cdPathEntry of cdPathEntries) {
 							try {
-								const fileStat = await this._fileService.resolve(URI.file(cdPathEntry), { resolveSingleChildDescendants: true });
+								const fileStat = await this._fileService.resolve(createUriFromLocalPath(cwd, cdPathEntry), { resolveSingleChildDescendants: true });
 								if (fileStat?.children) {
 									for (const child of fileStat.children) {
 										if (!child.isDirectory) {
@@ -610,7 +619,7 @@ export class TerminalCompletionService extends Disposable implements ITerminalCo
 			let homeResource: URI | string | undefined;
 			const home = this._getHomeDir(useWindowsStylePath, capabilities);
 			if (home) {
-				homeResource = URI.joinPath(URI.file(home), lastWordFolder.slice(1).replaceAll('\\ ', ' '));
+				homeResource = createUriFromLocalPath(cwd, home);
 			}
 			if (!homeResource) {
 				// Use less strong wording here as it's not as strong of a concept on Windows
@@ -685,3 +694,15 @@ function getIsAbsolutePath(shellType: TerminalShellType | undefined, pathSeparat
 	}
 	return useWindowsStylePath ? /^[a-zA-Z]:[\\\/]/.test(lastWord) : lastWord.startsWith(pathSeparator);
 }
+
+/**
+ * Creates a URI from an absolute path, preserving the scheme and authority from the cwd.
+ * For local file:// URIs, uses URI.file() which handles Windows path normalization.
+ * For remote URIs (e.g., vscode-remote://wsl+Ubuntu), preserves the remote context.
+ */
+function createUriFromLocalPath(cwd: URI, absolutePath: string): URI {
+	if (cwd.scheme === 'file') {
+		return URI.file(absolutePath);
+	}
+	return cwd.with({ path: absolutePath });
+}
```

`src/vs/workbench/contrib/terminalContrib/suggest/test/browser/terminalCompletionService.test.ts` (modified, +81/-0)

```diff
@@ -801,6 +801,87 @@ suite('TerminalCompletionService', () => {
 			});
 		});
 	}
+	if (!isWindows) {
+		suite('remote file completion (e.g. WSL)', () => {
+			const remoteAuthority = 'wsl+Ubuntu';
+			const remoteTestEnv: IProcessEnvironment = {
+				HOME: '/home/remoteuser',
+				USERPROFILE: '/home/remoteuser'
+			};
+
+			test('/absolute/path should preserve remote authority', async () => {
+				terminalCompletionService.processEnv = remoteTestEnv;
+				const resourceOptions: TerminalCompletionResourceOptions = {
+					cwd: URI.from({ scheme: 'vscode-remote', authority: remoteAuthority, path: '/home/remoteuser' }),
+					showDirectories: true,
+					pathSeparator: '/'
+				};
+				validResources = [
+					URI.from({ scheme: 'vscode-remote', authority: remoteAuthority, path: '/home' }),
+					URI.from({ scheme: 'vscode-remote', authority: remoteAuthority, path: '/home/remoteuser' }),
+				];
+				childResources = [
+					{ resource: URI.from({ scheme: 'vscode-remote', authority: remoteAuthority, path: '/home/remoteuser' }), isDirectory: true },
+				];
+				const result = await terminalCompletionService.resolveResources(resourceOptions, '/home/', 6, provider, capabilities);
+
+				// Check that results exist and have the correct scheme/authority
+				assert.ok(result && result.length > 0, 'Should return completions for remote absolute path');
+				// Verify completions contain paths resolved via the remote file service (not local file://)
+				const absoluteCompletion = result?.find(c => c.label === '/home/');
+				assert.ok(absoluteCompletion, 'Should have absolute path completion');
+				assert.ok(absoluteCompletion.detail?.includes('/home/'), 'Detail should show remote path');
+			});
+
+			test('~/ should preserve remote authority for tilde expansion', async () => {
+				terminalCompletionService.processEnv = remoteTestEnv;
+				const resourceOptions: TerminalCompletionResourceOptions = {
+					cwd: URI.from({ scheme: 'vscode-remote', authority: remoteAuthority, path: '/home/remoteuser/project' }),
+					showDirectories: true,
+					pathSeparator: '/'
+				};
+				validResources = [
+					URI.from({ scheme: 'vscode-remote', authority: remoteAuthority, path: '/home/remoteuser' }),
+					URI.from({ scheme: 'vscode-remote', authority: remoteAuthority, path: '/home/remoteuser/project' }),
+				];
+				childResources = [
+					{ resource: URI.from({ scheme: 'vscode-remote', authority: remoteAuthority, path: '/home/remoteuser/Documents' }), isDirectory: true },
+					{ resource: URI.from({ scheme: 'vscode-remote', authority: remoteAuthority, path: '/home/remoteuser/project' }), isDirectory: true },
+				];
+				const result = await terminalCompletionService.resolveResources(resourceOptions, '~/', 2, provider, capabilities);
+
+				// Check that results exist for remote tilde path
+				assert.ok(result && result.length > 0, 'Should return completions for remote tilde path');
+				// Verify the tilde path was resolved using the remote home directory
+				const documentsCompletion = result?.find(c => c.detail?.includes('Documents'));
+				assert.ok(documentsCompletion, 'Should find Documents folder from remote home');
+			});
+
+			test('./relative should preserve remote authority for relative paths', async () => {
+				terminalCompletionService.processEnv = remoteTestEnv;
+				const resourceOptions: TerminalCompletionResourceOptions = {
+					cwd: URI.from({ scheme: 'vscode-remote', authority: remoteAuthority, path: '/home/remoteuser/project' }),
+					showDirectories: true,
+					pathSeparator: '/'
+				};
+				validResources = [
+					URI.from({ scheme: 'vscode-remote', authority: remoteAuthority, path: '/home/remoteuser/project' }),
+				];
+				childResources = [
+					{ resource: URI.from({ scheme: 'vscode-remote', authority: remoteAuthority, path: '/home/remoteuser/project/src' }), isDirectory: true },
+					{ resource: URI.from({ scheme: 'vscode-remote', authority: remoteAuthority, path: '/home/remoteuser/project/docs' }), isDirectory: true },
+				];
+				const result = await terminalCompletionService.resolveResources(resourceOptions, './', 2, provider, capabilities);
+
+				// Check that results exist for remote relative path
+				assert.ok(result && result.length > 0, 'Should return completions for remote relative path');
+				// Verify completions are from the remote filesystem
+				const srcCompletion = result?.find(c => c.detail?.includes('/home/remoteuser/project/src'));
+				assert.ok(srcCompletion, 'Should find src folder completion with remote path in detail');
+			});
+		});
+	}
+
 	suite('completion label escaping', () => {
 		test('| should escape special characters in file/folder names for POSIX shells', async () => {
 			const resourceOptions: TerminalCompletionResourceOptions = {
```

### Issue A

```text
terminal.integrated.suggest with Remote - SSH suggests host directories

Connecting to a Linux remote from a Windows host with `terminal.integrated.suggest` enabled.

When typing `cd /` in the Linux terminal, it suggests directories from my Windows host instead of the Linux remote:

---
_VS Code version: Code - Insiders 1.101.0-insider (9bb394b245ee20e869120eefdc6929c580029adf, 2025-05-27T06:34:19.809Z)

Remote OS version: Linux x64 5.15.167.4-microsoft-standard-WSL2_
```

---

## P04

### Issue B

```text
Image carousel shows input elements

When working with the integrated browser and adding elements to chat, the element and a screenshot are added. Those elements now show up in the carousel and are broken: https://cleanshot.com/share/4Tk0ynGs
```

### Fix (commit)

**fix #[ref]. handle uint8array in addition to vsbuffer**

```text
fix #[ref]. handle uint8array in addition to vsbuffer
```

`src/vs/workbench/contrib/chat/test/browser/chatImageCarouselService.test.ts` (modified, +16/-0)

```diff
@@ -282,6 +282,22 @@ suite('ChatImageCarouselService helpers', () => {
 			assert.strictEqual(result.length, 1);
 			assert.strictEqual(result[0].images.length, 3);
 		});
+
+		test('image data is a plain Uint8Array usable by Blob constructor', async () => {
+			const request = makeRequest('req-1', [
+				makeImageVariableEntry({ value: new Uint8Array([1, 2, 3]) }),
+			], 'Screenshot request');
+			const response = makeResponse('req-1');
+
+			const result = await collectCarouselSections([request, response], async () => new Uint8Array());
+
+			assert.strictEqual(result.length, 1);
+			const data = result[0].images[0].data;
+			// data must be a Uint8Array (not VSBuffer or ArrayBuffer) so that
+			// new Blob([data]) in the carousel editor works correctly.
+			assert.ok(data instanceof Uint8Array, 'image data should be Uint8Array');
+			assert.deepStrictEqual([...data], [1, 2, 3]);
+		});
 	});
 
 });
```

`src/vs/workbench/contrib/imageCarousel/browser/imageCarouselEditor.ts` (modified, +2/-1)

```diff
@@ -389,7 +389,8 @@ export class ImageCarouselEditor extends EditorPane {
 
 		let buffer: Uint8Array;
 		if (image.data) {
-			buffer = image.data.buffer;
+			// Handle both VSBuffer (has .buffer property) and raw Uint8Array from chat attachments
+			buffer = image.data instanceof Uint8Array ? image.data : image.data.buffer;
 		} else if (image.uri) {
 			const content = await this._fileService.readFile(image.uri);
 			buffer = content.value.buffer;
```

### Issue A

```text
Chat image carousel shows broken images for element screenshots added with "Add Element to Chat"

Repro steps:
- Open Integrated browser, and browse to a website
- Use "Add element to chat" to add chat context, and send the message to the agent
- 🐛 Open the attached image in the image carousel. It will show as broken, despite it being attached properly to the chat message
```

---

## P05

### Issue B

```text
Screen reader announces redundant/unnecessary link information in Enable Bypass Approvals dialog:A11y_VisualStudioCode_Permissions levels in Copilot CLI_ScreenReader

## GitHub Tags
#A11yTCS;#Visual Studio Code Client; #SH_Integrated browser features_Win32_JUNE2026;#DesktopApp;#FTP;#Win32;#A11ySev3;#A11yMAS;#WCAG1.3.1;  #ScreenReader; #NVDA;

## Issue Subcategory 
Supplementary information is not programmatically associated 

## User Experience 
Screen reader users may not hear important helper text, requirements, or error context associated with a form field, so they may not understand how to complete it correctly.

## Repro Steps 
Turn on NVDA screen reader > Open VS Code > Copilot chat > Permission Picker combo box > Bypass approvals > “chat.permissions.default" link > Observe the issue: Screen reader announces redundant/unnecessary link information in Enable Bypass Approvals dialog.

## Actual Result 
After announcing the link name and role (e.g., “chat.permissions.default, link”), the screen reader further announces unnecessary information such as internal command text (e.g., “command:workbench.action.openSettings…”), which is not meaningful to users.

## Expected Result 
Screen reader should announce only meaningful and user-relevant information (link name and role). Internal or technical details (e.g., command paths or IDs) should not be exposed to assistive technologies.

## How to Fix 
 Use aria-describedby to reference visible helper or error text, or use aria-description when appropriate for concise descriptive text that is not otherwise visible. 

## Environment details 
Application Name: VS Code 

Edition Windows 11 Enterprise
Version 25H2
OS build 26200.8390
NVDA: 2025.3.3

## Note: 

- Please do not close this bug. This bug should only be closed by TCS, C+AI Accessibility tester after bug verification.
- "[Check out Accessibility Insights!](https://nam06.safelinks.protection.outlook.com/?url=https://accessibilityinsights.io/&data=02%7c01%7cv-stfe%40microsoft.com%7cb67b2c4b646d4f9561a208d6f4b5c39b%7c72f988bf86f141af91ab2d7cd011db47%7c1%7c0%7c636965458850501301&sdata=mxhokIKNMb22llsjXHLgU3XZibj1Qfx37rpY4PU2sfE%3D&reserved=0) - Identify accessibility bugs before check-in and make bug fixing faster and easier."

## Attachment
https://github.com/user-attachments/assets/a20b4afa-8bc7-483a-8b95-7fdf92907ee9
```

### Fix (pull request)

**Fix permission dialog link accessibility issues**

```text
<img width="629" height="450" alt="Screenshot 2026-06-15 at 3 57 49 PM" src="https://github.com/user-attachments/assets/ac0ad4a8-ec90-4fa6-9648-94f3aacc906a" />

## Summary

Fixes two accessibility issues with the `chat.permissions.default` link in the permission picker confirmation dialog:

### Screen reader announces redundant command URI (#[ref])

In the markdown renderer, when a link uses a `command:` URI and has no explicit title, the `title` attribute was falling back to the raw href (e.g., `command:workbench.action.openSettings?...`). Screen readers announce this `title`, causing redundant/confusing technical information after the link text. Now `command:` URIs without an explicit title get an empty title instead.

### Links distinguished only by color (#[ref])

Added `text-decoration: underline` to links within dialog messages so they have a non-color visual indicator (underline) in addition to color, meeting WCAG 1.4.1.

Fixes #[ref]
Fixes #[ref]
```

`src/vs/base/browser/markdownRenderer.ts` (modified, +7/-1)

```diff
@@ -129,14 +129,20 @@ const defaultMarkedRenderers = Object.freeze({
 			title = getLinkTitle(href);
 		}
 
+		// For command: URIs without an explicit title, avoid exposing the raw
+		// command string as a title/tooltip — screen readers announce it as
+		// redundant technical information (see #[ref]).
+		const isCommandUri = href.startsWith(`${Schemas.command}:`);
+
 		// HTML Encode href
 		href = href.replace(/&/g, '&amp;')
 			.replace(/</g, '&lt;')
 			.replace(/>/g, '&gt;')
 			.replace(/"/g, '&quot;')
 			.replace(/'/g, '&#39;');
 
-		return `<a href="${href}" title="${title || href}" draggable="false">${text}</a>`;
+		const effectiveTitle = title || (isCommandUri ? '' : href);
+		return `<a href="${href}" title="${effectiveTitle}" draggable="false">${text}</a>`;
 	},
 });
```

`src/vs/base/browser/ui/dialog/dialog.ts` (modified, +2/-0)

```diff
@@ -579,6 +579,8 @@ export class Dialog extends Disposable {
 			// eslint-disable-next-line no-restricted-syntax
 			for (const el of [...this.messageContainer.getElementsByTagName('a'), ...this.footerContainer?.getElementsByTagName('a') ?? []]) {
 				el.style.color = linkFgColor;
+				// Ensure links are distinguishable by more than just color (WCAG 1.4.1)
+				el.style.textDecoration = 'underline';
 			}
 		}
```

`src/vs/base/test/browser/markdownRenderer.test.ts` (modified, +1/-1)

```diff
@@ -302,7 +302,7 @@ suite('MarkdownRenderer', () => {
 		});
 
 		const result: HTMLElement = store.add(renderMarkdown(md)).element;
-		assert.strictEqual(result.innerHTML, `<p><a href="" title="command:doFoo" draggable="false" data-href="command:doFoo">command1</a> <a href="" data-href="command:doFoo">command2</a></p>`);
+		assert.strictEqual(result.innerHTML, `<p><a href="" title="" draggable="false" data-href="command:doFoo">command1</a> <a href="" data-href="command:doFoo">command2</a></p>`);
 	});
 
 	test('Should remove relative links if there is no base url', () => {
```

### Issue A

```text
The link “chat.permissions.default” is visually distinguished only by color:A11y_VisualStudioCode_Permissions levels in Copilot CLI_Use of color

## GitHub Tags
#A11yTCS;#Visual Studio Code Client; #SH_Integrated browser features_Win32_JUNE2026;#DesktopApp;#FTP;#Win32;#A11ySev2;#A11yMAS;#WCAG1.4.1;

## Issue Subcategory 
Links distinguished only by color 

## User Experience 
Users with color deficiencies cannot distinguish inline links from surrounding body text. They may miss important navigation options entirely. 

## Repro Steps 
Open VS Code > Copilot chat > Permission Picker combo box > Bypass approvals > “chat.permissions.default" link > Observe the issue: Links distinguished only by color 

## Actual Result 
The link “chat.permissions.default” is visually distinguished only by color (blue text) and does not have any additional non-color visual indicator such as underline or styling.

## Expected Result 
Links should have a non-color visual indicator (e.g., underline, bold text, or icon) in addition to color so that they are distinguishable from surrounding text for all users.

## How to Fix 
Add text-decoration: underline to inline links, or provide another non-color visual cue (bold, border-bottom). Ensure the link color also meets 3:1 contrast against surrounding text. 

## Environment details 
Application Name: VS Code 

Edition Windows 11 Enterprise
Version 25H2
OS build 26200.8390

## Note:

- Please do not close this bug. This bug should only be closed by TCS, C+AI Accessibility tester after bug verification.
- "[Check out Accessibility Insights!](https://nam06.safelinks.protection.outlook.com/?url=https://accessibilityinsights.io/&data=02%7c01%7cv-stfe%40microsoft.com%7cb67b2c4b646d4f9561a208d6f4b5c39b%7c72f988bf86f141af91ab2d7cd011db47%7c1%7c0%7c636965458850501301&sdata=mxhokIKNMb22llsjXHLgU3XZibj1Qfx37rpY4PU2sfE%3D&reserved=0) - Identify accessibility bugs before check-in and make bug fixing faster and easier."

## Attachment

https://github.com/user-attachments/assets/838d41a8-5a71-4493-a06e-0d5ea785ae18
```

---

## P06

### Issue B

```text
[Error] [GitHub.copilot-chat] unhandlederror-GitHubLoginFailed

## Error Message
`

## Stack Trace
> ⚠️ **Stack not deminified** — no frames could be mapped to original source. The frames below are minified; line/column numbers refer to the bundled JavaScript, not the original TypeScript source. To deminify, either re-run the `create_issue` MCP tool with the VS Code build commit hash (and, for extension errors, the extension id + version), or call the standalone `deminify_stack` MCP tool.

`

## Details
| Property | Value |
| --- | --- |
| Bucket ID | [`5493ebc0-0e25-bc18-4504-996429897849`](https://errors.code.visualstudio.com/bucket/5493ebc0-0e25-bc18-4504-996429897849?product=VSCode&extension=GitHub.copilot-chat&commit=6928394f91b684055b873eecb8bc281365131f1c) |
| Extension Version | 0.52.0 |
| Last Seen | Mon Jun 15 2026 23:58:17 GMT+0000 (Coordinated Universal Time) |
| Platforms | win32 |
| Product | VSCode |

---
*This issue was automatically created from the VS Code Errors Dashboard*
```

### Fix (pull request)

**fix: surface underlying cause in ExtensionError for telemetry (fixes #[ref])**

```text
### Summary

The error-telemetry bucket `[GitHub.copilot-chat] unhandlederror-Error in extension github.copilot-chat: FAILED to handle event` is a **diagnosability defect in core VS Code**, not a single copilot-chat bug. Every extension **event-listener** failure routed through `_asExtensionEvent` is wrapped in an `ExtensionError` whose constructor does `message ?? cause.message` — when the constant context label `'FAILED to handle event'` is supplied, the **real underlying error's message is discarded**, and the wrapper's own generic event-dispatch stack stands in for the cause's stack. Because the telemetry pipeline (`packErrorForTelemetry`) and the server-side bucket fingerprint key on the top-level `message`/`stack`, **all distinct copilot-chat listener failures collapse into one bucket** (94,695 hits / 2,058 users on stable `0.52.0`) carrying a constant message and a `MessagePortMain.emit` stack — the actual error is unrecoverable from telemetry.

The fix restores the cause's message and stack onto the `ExtensionError` so each real failure is separately bucketed and diagnosable, without swallowing or silencing anything — the error still throws and still reaches telemetry, it simply carries its real identity.

Fixes #[ref]
Recommended reviewer: `@jrieken`

### Culprit Commit

`d162ceb7fecc3476f27d75196e3dd71b06c51bc1` — *"extension events use new `ExtensionError` so that these errors don't make it into 'normal' error telemetry"* (PR #[ref], fixes #[ref]), by **`@jrieken`**, 2024-12-17.

This commit introduced the `ExtensionError` wrapper for the `_asExtensionEvent` path. Its intent — keep extension event errors out of "normal" core error telemetry and attribute them to the extension — is correct. The unintended side effect is the `message ?? cause.message` collapse described above: routing these errors to extension-attributed telemetry while replacing the cause's message with a constant label merges every distinct failure into a single fingerprint. The bucket is therefore "pre-existing across versions" rather than caused by a recent copilot-chat change; it spikes on each stable rollout (hence `stable-anomaly`) because that is when the aggregate volume of all copilot-chat event errors becomes visible.

Note: the shipped build is a shallow/grafted checkout, so `git blame` could not be run locally; the culprit was identified via GitHub commit history on the affected files.

### Code Flow

```mermaid
flowchart TD
    A["Main thread sends RPC to ext host"] --> B["MessagePortMain.emit message event"]
    B --> C["RPCProtocol dispatch to ExtHost API accept handler"]
    C --> D["VS Code Event fires"]
    D --> E["_asExtensionEvent wrapper listener (extHost.api.impl.ts:279-291)"]
    E --> F["copilot-chat listener throws real Error = cause"]
    F --> G["catch: new ExtensionError(ext, cause, 'FAILED to handle event') (extHost.api.impl.ts:285)"]
    G --> H["ExtensionError ctor uses message ?? cause.message: real message discarded, generic stack kept 
```

`src/vs/platform/extensions/common/extensions.ts` (modified, +8/-1)

```diff
@@ -506,9 +506,16 @@ export class ExtensionError extends Error {
 	readonly extension: ExtensionIdentifier;
 
 	constructor(extensionIdentifier: ExtensionIdentifier, cause: Error, message?: string) {
-		super(`Error in extension ${ExtensionIdentifier.toKey(extensionIdentifier)}: ${message ?? cause.message}`, { cause });
+		const detail = message && cause?.message ? `${message}: ${cause.message}` : (message ?? cause?.message);
+		super(`Error in extension ${ExtensionIdentifier.toKey(extensionIdentifier)}: ${detail}`, { cause });
 		this.name = 'ExtensionError';
 		this.extension = extensionIdentifier;
+		// Adopt the underlying cause's stack so error telemetry buckets by the real
+		// failure site inside the extension instead of the generic event-dispatch
+		// frames. Extension attribution relies on `this.extension`, not this stack.
+		if (cause?.stack) {
+			this.stack = cause.stack;
+		}
 	}
 }
```

### Issue A

```text
[Error] [GitHub.copilot-chat] unhandlederror-Error in extension github.copilot-chat: FAILED to handle event

## Error Message
`

## Stack Trace
> ⚠️ **Stack not deminified** — no frames could be mapped to original source. The frames below are minified; line/column numbers refer to the bundled JavaScript, not the original TypeScript source. To deminify, either re-run the `create_issue` MCP tool with the VS Code build commit hash (and, for extension errors, the extension id + version), or call the standalone `deminify_stack` MCP tool.

`

## Details
| Property | Value |
| --- | --- |
| Bucket ID | [`31cf12f6-e2a0-b328-4bd7-b8294e0963b2`](https://errors.code.visualstudio.com/bucket/31cf12f6-e2a0-b328-4bd7-b8294e0963b2?product=VSCode&extension=GitHub.copilot-chat&commit=6928394f91b684055b873eecb8bc281365131f1c) |
| Extension Version | 0.52.0 |
| Last Seen | Mon Jun 15 2026 23:49:25 GMT+0000 (Coordinated Universal Time) |
| Platforms | win32 |
| Product | VSCode |

---
*This issue was automatically created from the VS Code Errors Dashboard*
```

---

## P07

### Issue B

```text
editor.accessibilitySupport "no" resets when it detects a screen reader

- VS Code Version: 1.108.0
- OS Version: MacOS 26.2

1. Open VS Code
2. Check that `[editor.accessibilitySupport](vscode://settings/editor.accessibilitySupport)` is set to "off"
3. Use Wispr or MacOS Dictation to create content into a document
4. Notice that Screen Reader Optimized is now "on"

This is a small but really annoying bug as I use Wispr Flow a lot and it constantly turns it on and I have not found a way yet of forcing it to remain off.
```

### Fix (pull request)

**Respect explicit editor.accessibilitySupport setting in accessibility mode resolution**

```text
fixes #[ref]

Changed accessibility mode config lookup to use inspect-based explicit scope precedence instead of getValue in AccessibilityService, so explicit off/on settings are respected consistently (not accidentally treated like auto when OS screen reader state changes).
```

`src/vs/platform/accessibility/browser/accessibilityService.ts` (modified, +16/-1)

```diff
@@ -137,10 +137,25 @@ export class AccessibilityService extends Disposable implements IAccessibilitySe
 	}
 
 	isScreenReaderOptimized(): boolean {
-		const config = this._configurationService.getValue('editor.accessibilitySupport');
+		const config = this.getAccessibilitySupportConfigurationValue();
 		return config === 'on' || (config === 'auto' && this._accessibilitySupport === AccessibilitySupport.Enabled);
 	}
 
+	private getAccessibilitySupportConfigurationValue(): 'auto' | 'off' | 'on' {
+		const inspectedValue = this._configurationService.inspect<'auto' | 'off' | 'on'>('editor.accessibilitySupport');
+
+		// Resolve the setting explicitly in scope precedence order to avoid relying on
+		// resource-dependent resolution in this global service.
+		return inspectedValue.policyValue
+			?? inspectedValue.memoryValue
+			?? inspectedValue.workspaceFolderValue
+			?? inspectedValue.workspaceValue
+			?? inspectedValue.userValue
+			?? inspectedValue.applicationValue
+			?? inspectedValue.defaultValue
+			?? 'auto';
+	}
+
 	get onDidChangeReducedMotion(): Event<void> {
 		return this._onDidChangeReducedMotion.event;
 	}
```

### Issue A

```text
Using dictation tool (Wispr Flow) modifies `editor.accessibilitySupport` key in user settings

I use Wispr Flow for dictation, and VS Code detects that I am reading a screen reader. It shows "Screen Reader Optimized" in the bottom bar and emits sounds for autocomplete, finished commands in the terminal, etc.

I have set `"editor.accessibilitySupport": "off"` in my user settings, but VS Code resets it to `"editor.accessibilitySupport": "on"` when I use Wispr Flow. Setting `"editor.accessibilitySupport": "off"` in the workspace settings seems to work though.

I would like to globally disable the Screen Reader Optimized feature.
```

---

## P08

### Issue B

```text
Agents - multi-file diff editors do not have the "Open File" action
```

### Fix (pull request)

**Agents - fix "Open Changes" alt action **

```text
Fixes #[ref]
```

`src/vs/sessions/contrib/changes/browser/changesActions.ts` (modified, +17/-5)

```diff
@@ -318,7 +318,17 @@ class ChangesetOperationsActionControllerContribution extends Disposable impleme
 							toggled: ContextKeyExpr.in(
 								SessionChangesFileResourceContext.key,
 								SessionChangesReviewedFilesContext.key),
-							menu: {
+							menu: [{
+								id: MenuId.AgentsChangeInlineToolbar,
+								// This is a temporary solution until the agent host protocol
+								// adds support to specify operations for each individual file
+								when: operation.group === 'review'
+									? ContextKeyExpr.false()
+									: ContextKeyExpr.true(),
+								group: 'navigation',
+								order: 100
+							},
+							{
 								id: MenuId.MultiDiffEditorFileToolbar,
 								// This is a temporary solution until the agent host protocol
 								// adds support to specify operations for each individual file
@@ -337,19 +347,21 @@ class ChangesetOperationsActionControllerContribution extends Disposable impleme
 									: ContextKeyExpr.equals('resourceScheme', 'changes-multi-diff-source'),
 								group: 'navigation',
 								order: 100
-							}
+							}]
 						});
 					}
 
 					async run(accessor: ServicesAccessor, ...args: unknown[]): Promise<void> {
 						const activeEditorPane = accessor.get(IEditorService).activeEditorPane;
 
-						if (args.length === 0 || !(args[0] instanceof URI)) {
+						// The Changes view provides the resource as the third argument (uses a
+						// custom action runner) while the multi-file diff editor provides the
+						// resource as the first argument.
+						const resource = args.length === 3 ? args[2] : args[0];
+						if (!resource || !(resource instanceof URI)) {
 							return;
 						}
 
-						const resource = args[0];
-
 						// Optimistic update the state
 						if (operation.id === 'mark-as-reviewed') {
 							// Update context key for the toolbar
```

`src/vs/sessions/contrib/changes/browser/changesViewRenderer.ts` (modified, +11/-77)

```diff
@@ -7,16 +7,14 @@ import * as dom from '../../../../base/browser/dom.js';
 import { ICompressedTreeElement, ICompressedTreeNode } from '../../../../base/browser/ui/tree/compressedObjectTreeModel.js';
 import { ICompressibleTreeRenderer } from '../../../../base/browser/ui/tree/objectTree.js';
 import { ITreeNode } from '../../../../base/browser/ui/tree/tree.js';
-import { ActionRunner, toAction } from '../../../../base/common/actions.js';
+import { ActionRunner } from '../../../../base/common/actions.js';
 import { DisposableStore } from '../../../../base/common/lifecycle.js';
-import { autorun, derived, IObservable, observableFromEvent } from '../../../../base/common/observable.js';
+import { autorun } from '../../../../base/common/observable.js';
 import { basename, dirname, extUriBiasedIgnorePathCase, relativePath } from '../../../../base/common/resources.js';
 import { IResourceNode, ResourceTree } from '../../../../base/common/resourceTree.js';
-import { ThemeIcon } from '../../../../base/common/themables.js';
 import { URI } from '../../../../base/common/uri.js';
-import { getActionBarActions } from '../../../../platform/actions/browser/menuEntryActionViewItem.js';
-import { WorkbenchToolBar } from '../../../../platform/actions/browser/toolbar.js';
-import { IMenu, IMenuService, MenuId } from '../../../../platform/actions/common/actions.js';
+import { MenuWorkbenchToolBar } from '../../../../platform/actions/browser/toolbar.js';
+import { MenuId } from '../../../../platform/actions/common/actions.js';
 import { IContextKey, IContextKeyService } from '../../../../platform/contextkey/common/contextkey.js';
 import { FileKind } from '../../../../platform/files/common/files.js';
 import { IInstantiationService } from '../../../../platform/instantiation/common/instantiation.js';
@@ -28,7 +26,7 @@ import { ChatContextKeys } from '../../../../workbench/contrib/chat/common/actio
 import { isIChatSessionFileChange2 } from '../../../../workbench/contrib/chat/common/chatSessionsService.js';
 import { ModifiedFileEntryState } from '../../../../workbench/contrib/chat/common/editing/chatEditingService.js';
 import { ISessionsService } from '../../../services/sessions/browser/sessionsService.js';
-import { GITHUB_REMOTE_FILE_SCHEME, ISessionChangeset, ISessionChangesetOperation, ISessionFileChange, SessionChangesetOperationScope } from '../../../services/sessions/common/session.js';
+import { GITHUB_REMOTE_FILE_SCHEME, ISessionFileChange } from '../../../services/sessions/common/session.js';
 import { ActiveSessionContextKeys, ChangesContextKeys, ChangesViewMode } from '../common/changes.js';
 import { IChangesViewService } from '../common/changesViewService.js';
 
@@ -157,8 +155,7 @@ export function buildTreeChildren(items: IChangesFileItem[], treeRootInfo?: ICha
 
 interface IChangesTreeTemplate {
 	readonly label: IResourceLabel;
-	readonly toolbar: WorkbenchToolBar;
-	readonly toolbarMenu: IMenu;
+	readonly toolbar: MenuWorkbenchToolBar;
 	readonly changeKindContextKey: IContextKey<'root' | 'folder' | 'file'>;
 	readonly reviewCommentsBadge: HTMLElement;
 	readonly agentFeedbackBadge: HTMLElement;
@@ -174,9 +171,6 @@ export class ChangesTreeRenderer implements ICompressibleTreeRenderer<ChangesTre
 	static TEMPLATE_ID = 'changesTreeRenderer';
 	readonly templateId: string = ChangesTreeRenderer.TEMPLATE_ID;
 
-	private readonly _changeset: IObservable<ISessionChangeset | undefined>;
-	private readonly _operations: IObservable<readonly ISessionChangesetOperation[]>;
-
 	constructor(
 		private labels: ResourceLabels,
 		private actionRunner: ActionRunner | undefined,
@@ -185,22 +179,8 @@ export class ChangesTreeRenderer implements ICompressibleTreeRenderer<ChangesTre
 		@IChangesViewService private readonly changesViewService: IChangesViewService,
 		@IContextKeyService private readonly contextKeyService: IContextKeyService,
 		@ILabelService private readonly labelService: ILabelService,
-		@IMenuService private readonly menuService: IMenuService,
 		@ISessionsService private readonly sessionsService: ISessionsService,
-	) {
-		this._changeset = derived(reader => {
-			return changesViewService.activeSessionChangesetObs.read(reader);
-		});
-
-		this._operations = derived(reader => {
-			const activeSessionChangeset = changesViewService.activeSessionChangesetObs.read(reader);
-			const activeSessionChangesetOperations = activeSessionChangeset?.operations.read(reader);
-
-			return activeSessionChangesetOperations
-				? activeSessionChangesetOperations.filter(o => o.scopes.includes(SessionChangesetOperationScope.Resource))
-				: [];
-		});
-	}
+	) { }
 
 	renderTemplate(container: HTMLElement): IChangesTreeTemplate {
 		const templateDisposables = new DisposableStore();
@@ -222,11 +202,11 @@ export class ChangesTreeRenderer implements ICompressibleTreeRenderer<ChangesTre
 		const actionBarContainer = $('.chat-collapsible-list-action-bar');
 		const contextKeyService = templateDisposables.add(this.contextKeyService.createScoped(actionBarContainer));
 		const scopedInstantiationService = templateDisposables.add(this.instantiationService.createChild(new ServiceCollection([IContextKeyService, contextKeyService])));
-		const toolbar = templateDisposables.add(scopedInstantiationService.createInstance(WorkbenchToolBar, actionBarContainer, { actionRunner: this.actionRunner, menuOptions: { shouldForwardArgs: true, arg: undefined } }));
+		const toolbar = templateDisposables.add(scopedInstantiationService.createInstance(MenuWorkbenchToolBar, actionBarContainer, MenuId.AgentsChangeInlineToolbar, {
+			menuOptions: { shouldForwardArgs: true, arg: undefined }, actionRunner: this.actionRunner
+		}));
 		label.element.appendChild(actionBarContainer);
 
-		const toolbarMenu = templateDisposables.add(this.menuService.createMenu(MenuId.AgentsChangeInlineToolbar, contextKeyService));
-
 		templateDisposables.add(bindContextKey(ChatContextKeys.agentSessionType, contextKeyService, reader => {
 			const activeSession = this.sessionsService.activeSession.read(reader);
 			return activeSession?.sessionType ?? '';
@@ -245,7 +225,7 @@ export class ChangesTreeRenderer implements ICompressibleTreeRenderer<ChangesTre
 		const decorationBadge = dom.$('.changes-decoration-badge');
 		label.element.appendChild(decorationBadge);
 
-		return { label, toolbar, toolbarMenu, changeKindContextKey, reviewCommentsBadge, agentFeedbackBadge, decorationBadge, addedSpan, removedSpan, lineCountsContainer, elementDisposables: new DisposableStore(), templateDisposables };
+		return { label, toolbar, changeKindContextKey, reviewCommentsBadge, agentFeedbackBadge, decorationBadge, addedSpan, removedSpan, lineCountsContainer, elementDisposables: new DisposableStore(), templateDisposables };
 	}
 
 	renderElement(node: ITreeNode<ChangesTreeElement, void>, _index: number, templateData: IChangesTreeTemplate): void {
@@ -380,49 +360,7 @@ export class ChangesTreeRenderer implements ICompressibleTreeRenderer<ChangesTre
 			templateData.label.element.querySelector('.monaco-icon-name-container')?.classList.remove('modified');
 		}
 
-		// Menu actions
-		const menuActionsObs = observableFromEvent(templateData.toolbarMenu.onDidChange, () => {
-			return getActionBarActions(templateData.toolbarMenu.getActions({ shouldForwardArgs: true }));
-		});
-
-		// Operation actions
-		const operationActionsObs = derived(reader => {
-			const changeset = this._changeset.read(reader);
-			if (!changeset) {
-				return [];
-			}
-
-			// For the time being we omit operations in the
-			// 'review' group until we better understand how
-			// we want to render them in the list/tree.
-			const operations = this._operations.read(reader)
-				.filter(operation => operation.group !== 'review');
-
-			const actions = operations.map(operation => toAction({
-				id: operation.id,
-				label: operation.label,
-				class: operation.icon
-					? ThemeIcon.asClassName(operation.icon)
-					: undefined,
-				enabled: true,
-				run: () => changeset.invokeOperation(operation.id, {
-					kind: 'resource',
-					resource: data.uri,
-				})
-			}));
-
-			return actions;
-		});
-
-		templateData.elementDisposables.add(autorun(reader => {
-			const operationActions = operationActionsObs.read(reader);
-			const menuActions = menuActionsObs.read(reader);
-
-			templateData.toolbar.setActions([...menuActions.primary, ...operationActions], menuActions.secondary);
-		}));
-
 		templateData.toolbar.context = data;
-
 		templateData.changeKindContextKey.set('file');
 	}
 
@@ -440,9 +378,7 @@ export class ChangesTreeRenderer implements ICompressibleTreeRenderer<ChangesTre
 		templateData.decorationBadge.style.display = 'none';
 		templateData.lineCountsContainer.style.display = 'none';
 
-		templateData.toolbar.setActions([], []);
 		templateData.toolbar.context = data.uri;
-
 		templateData.changeKindContextKey.set('root');
 	}
 
@@ -458,9 +394,7 @@ export class ChangesTreeRenderer implements ICompressibleTreeRenderer<ChangesTre
 		templateData.decorationBadge.style.display = 'none';
 		templateData.lineCountsContainer.style.display = 'none';
 
-		templateData.toolbar.setActions([], []);
 		templateData.toolbar.context = node;
-
 		templateData.changeKindContextKey.set('folder');
 	}
```

### Issue A

```text
Agents - open single diff editor alt action is not available

1. Open the Agents window
2. Create a new session that produces changes
3. Open the Changes view
 * Confirm that each file has an "Open File" action with "Open Changes" as an alt action
```

---

## P09

### Issue B

```text
Model keeps switching back to 5.6 Sol

1. Have a chat in model A
2. Interact with another chat in model B
3. Go back to the first chat, and you're now on 5.6 Sol (for me)

Marking 'important' since this will be bad for UBB users as model switches bust prompt caches.

https://github.com/user-attachments/assets/9f489172-79cf-4cba-9c62-c81c109ae5ca

> I know there has been some work in this area, but the way I had this set up in the agent host world is that the model is retained on the draft state of the agent host session and then the model picker (and general input state) is driven off that for AH sessions--the agent host is the broker for the point of truth when seeding input for an existing chat. New chat is up to the UI to do whatever it wants. Lmk if assistance is needed here!
```

### Fix (pull request)

**sessions: scope model and agent selection per chat**

```text
Fixes #[ref]

## What

In the Agents window a session can contain multiple peer chats (tabs). The model/agent decision is meant to be **per chat**, but changing the model or agent in one chat appeared to change it in the other chats of the same session.

## Why

The selection had an asymmetric read/write path in `VisibleSession` (the `IActiveSession` the Agents window pickers bind to):

- **Write path** — `provider.setModel`/`setAgent` already target the active chat's resource (`_activeChatResource` → `activeSession.activeChat.resource`), and each `IChat` owns its own `modelId`/`mode` observables.
- **Read path** — `VisibleSession.modelId`/`mode` returned the **session/default chat's** observables, ignoring which chat tab was active. So the picker always displayed (and re-applied) the default chat's selection.

## Change

`VisibleSession.modelId`/`mode` now derive from the **active chat**:

```ts
this._activeChatModelId = derived(this, reader => this._activeChat.read(reader).modelId.read(reader));
this._activeChatMode    = derived(this, reader => this._activeChat.read(reader).mode.read(reader));
```

For single-chat sessions the active chat is the main chat, so behavior is unchanged. For multi-chat sessions each tab keeps its own model/agent. The derive is reactive, so a provider-side `setModel`/`setAgent` on the active chat re-drives the picker.

## Notes for reviewers

- Change is confined to `src/vs/sessions`.
- Added a unit test in `visibleSessions.test.ts` asserting `modelId`/`mode` follow `setActiveChat`.

## Validation

- `npm run typecheck-client` ✅
- `npm run valid-layers-check` ✅
- `scripts/test.sh --grep "VisibleSession"` ✅ (55 passing, incl. new test)
- eslint on changed files ✅
```

`src/vs/sessions/services/sessions/browser/visibleSessions.ts` (modified, +14/-2)

```diff
@@ -32,6 +32,15 @@ export class VisibleSession extends Disposable implements IActiveSession {
 	private readonly _activeChat: ISettableObservable<IChat>;
 	readonly activeChat: IObservable<IChat>;
 
+	/**
+	 * Model and mode are scoped to the active chat so the Agents window pickers
+	 * read and write the selection of the currently focused chat, not the
+	 * session/default chat. Sessions with multiple peer chats keep an
+	 * independent model/agent per chat.
+	 */
+	private readonly _activeChatModelId: IObservable<string | undefined>;
+	private readonly _activeChatMode: IObservable<{ readonly id: string; readonly kind: string } | undefined>;
+
 	/** Resource strings of chats that have been closed (hidden from the tab strip). */
 	private readonly _closedChatUris: ISettableObservable<ReadonlySet<string>>;
 	readonly openChats: IObservable<readonly IChat[]>;
@@ -47,6 +56,9 @@ export class VisibleSession extends Disposable implements IActiveSession {
 		this._activeChat = observableValue<IChat>(`activeChat-${_session.sessionId}`, initialChat);
 		this.activeChat = this._activeChat;
 
+		this._activeChatModelId = derived(this, reader => this._activeChat.read(reader).modelId.read(reader));
+		this._activeChatMode = derived(this, reader => this._activeChat.read(reader).mode.read(reader));
+
 		// Seed the closed set from persisted state, but never hide the chat that
 		// is being restored as active, nor the main chat (which can never be
 		// closed and must always remain in the tab strip).
@@ -137,8 +149,8 @@ export class VisibleSession extends Disposable implements IActiveSession {
 	get status() { return this._session.status; }
 	get changes() { return this._session.changes; }
 	get changesets() { return this._session.changesets; }
-	get modelId() { return this._session.modelId; }
-	get mode() { return this._session.mode; }
+	get modelId() { return this._activeChatModelId; }
+	get mode() { return this._activeChatMode; }
 	get loading() { return this._session.loading; }
 	get isArchived() { return this._session.isArchived; }
 	get isRead() { return this._session.isRead; }
```

`src/vs/sessions/services/sessions/test/browser/visibleSessions.test.ts` (modified, +35/-0)

```diff
@@ -1055,3 +1055,38 @@ suite('VisibleSession - visibleChatTabs', () => {
 		assert.deepStrictEqual(visible.visibleChatTabs.get().map(c => c.title.get()), ['main', 'draft', 'second']);
 	});
 });
+
+suite('VisibleSession - per-chat model/mode', () => {
+
+	const disposables = ensureNoDisposablesAreLeakedInTestSuite();
+
+	function makeChat(id: string, modelId: string | undefined, modeId: string | undefined): IChat {
+		return {
+			...stubChat,
+			resource: URI.parse(`test:///chat/${id}`),
+			title: constObservable(id),
+			modelId: constObservable(modelId),
+			mode: constObservable(modeId ? { id: modeId, kind: 'agent' } : undefined),
+		};
+	}
+
+	test('modelId and mode follow the active chat, not the session/default chat', () => {
+		const first = makeChat('first', 'model-1', 'agent-1');
+		const second = makeChat('second', 'model-2', 'agent-2');
+		const base = stubSession('S');
+		const session: ISession = { ...base, chats: constObservable([first, second]), mainChat: constObservable(first) };
+		const visible = disposables.add(new VisibleSession(session, first));
+
+		assert.deepStrictEqual(
+			{ modelId: visible.modelId.get(), mode: visible.mode.get() },
+			{ modelId: 'model-1', mode: { id: 'agent-1', kind: 'agent' } },
+		);
+
+		visible.setActiveChat(second);
+
+		assert.deepStrictEqual(
+			{ modelId: visible.modelId.get(), mode: visible.mode.get() },
+			{ modelId: 'model-2', mode: { id: 'agent-2', kind: 'agent' } },
+		);
+	});
+});
```

### Issue A

```text
Agents window: model/agent selection is shared across chats in a session instead of per chat

## Describe the bug

In the Agents window, a single session can contain multiple peer chats (tabs). Changing the **agent** or **model** in one chat also changes it in the other chats of the same session. These decisions should be scoped per chat.

## Steps to Reproduce

1. Open the Agents window and start an agent-host session that supports multiple chats.
2. Add a second chat to the session (so the session has 2+ chat tabs).
3. In chat A, change the model (or the agent).
4. Switch to chat B.

**Expected:** Chat B keeps its own model/agent selection, independent of chat A.
**Actual:** The model/agent picker reflects (and is driven by) a single shared selection, so changing it in one chat appears to change it in the others.

## Root cause

The provider's write path (`setModel`/`setAgent`) already targets the active chat's resource, and each `IChat` carries its own `modelId`/`mode` observables. However, `VisibleSession` (the `IActiveSession` implementation that the Agents window model/agent pickers bind to) exposed the **session/default chat's** `modelId`/`mode` rather than the active chat's. So the read path ignored which chat tab was active, making the selection appear shared.

## Area

- Agents window (`src/vs/sessions`)
```

---

## P10

### Issue B

```text
[1.122.0 regression] Rerun Task is broken

- Define a task in tasks.json.
- Run the task via the Run Task... menu.
- Click the circular Rerun Task icon.

Actual behavior:
The task disappears

Expected behavior:
The task should be restarted
```

### Fix (pull request)

**Fix terminal "Rerun Task" closing the task without restarting it**

```text
## Description

The terminal "Rerun Task" button terminated the active task but never restarted it.

`_restart()` awaits `TerminalTaskSystem.terminate()` before calling `run()`, but `terminate()` resolved its promise solely from the terminal's `onExit` event. When a task terminal is disposed, `TerminalInstance._onProcessExit` bails out after `await this._flushXtermData()` (it hits `if (this.isDisposed) return`), so `onExit` never fires — only `onDisposed` does. The terminate promise never settles, `_restart()` is stuck awaiting it, and the task is closed but never re-run.

Changes in `terminalTaskSystem.ts` `terminate()`:

- **Settle on first event** — resolve on whichever of `onExit`/`onDisposed` fires first, guarded against double-resolution, so the restart flow always proceeds to `run()`.
- **Clear `_activeTasks`** — remove the terminated task from `_activeTasks` (matching `terminateAll()`), preventing `run()` from throwing "There is already a task running" on the stale entry.

```ts
const finish = () => {
    if (resolved) { return; }
    resolved = true;
    onExit.dispose();
    onDisposedListener.dispose();
    const terminatedTask = activeTerminal.task;
    if (this._activeTasks[mapKey] === activeTerminal) {
        delete this._activeTasks[mapKey];
    }
    resolve({ success: true, task: terminatedTask });
};
const onDisposedListener = terminal.onDisposed(t => { this._fireTaskEvent(TaskEvent.terminated(task, t.instanceId, t.exitReason)); finish(); });
const onExit = terminal.onExit(() => { /* fire terminated event */ finish(); });
terminal.dispose();
```
```

`src/vs/workbench/contrib/tasks/browser/terminalTaskSystem.ts` (modified, +23/-5)

```diff
@@ -473,19 +473,37 @@ export class TerminalTaskSystem extends Disposable implements ITaskSystem {
 			return Promise.resolve<ITaskTerminateResponse>({ success: false, task: undefined });
 		}
 		return new Promise<ITaskTerminateResponse>((resolve, reject) => {
+			const mapKey = task.getMapKey();
+			let resolved = false;
+			// The terminal can be disposed without ever firing `onExit` (the exit event is
+			// skipped when the instance is disposed while flushing its data). Resolve on
+			// whichever of `onExit`/`onDisposed` fires first and remove the task from the
+			// active tasks so callers such as task restart/rerun always proceed to re-run
+			// the task instead of hanging on a promise that never settles.
+			const finish = () => {
+				if (resolved) {
+					return;
+				}
+				resolved = true;
+				onExit.dispose();
+				onDisposedListener.dispose();
+				const terminatedTask = activeTerminal.task;
+				if (this._activeTasks[mapKey] === activeTerminal) {
+					delete this._activeTasks[mapKey];
+				}
+				resolve({ success: true, task: terminatedTask });
+			};
 			const onDisposedListener = terminal.onDisposed(terminal => {
 				this._fireTaskEvent(TaskEvent.terminated(task, terminal.instanceId, terminal.exitReason));
-				onDisposedListener.dispose();
+				finish();
 			});
 			const onExit = terminal.onExit(() => {
-				const task = activeTerminal.task;
 				try {
-					onExit.dispose();
-					this._fireTaskEvent(TaskEvent.terminated(task, terminal.instanceId, terminal.exitReason));
+					this._fireTaskEvent(TaskEvent.terminated(activeTerminal.task, terminal.instanceId, terminal.exitReason));
 				} catch (error) {
 					// Do nothing.
 				}
-				resolve({ success: true, task: task });
+				finish();
 			});
 			terminal.dispose();
 		});
```

### Fix (pull request)

**Fix Rerun Task closing/removing one of the terminals**

```text
Fixes #[ref]
Fixes #[ref]

Release-branch companion: #[ref]

https://github.com/user-attachments/assets/2a6e4519-c610-472d-9c66-0e3c73194250


## Background

The original bug ([#[ref]](#[ref])) was that the terminal "Rerun Task" button terminated the task but never restarted it. My earlier fix ([#[ref]](#[ref])) made `TerminalTaskSystem.terminate()` resolve on either `onExit` *or* `onDisposed` so the restart flow always proceeded.

That fixed the hang in OSS, but the test case in [internalbacklog#7917](#[ref]) still reproduces — rerunning one of the "VS Code - Build" subtasks removes that task entry from the list (the terminal stays, the entry vanishes).

## Real root cause

The actual culprit is [#[ref]](#[ref]) (`fix: guard _onProcessExit after async flush against disposal race`), which added an `if (this.isDisposed) return;` early-exit in `TerminalInstance._onProcessExit` immediately after `await this._flushXtermData()`. That guard sits **before** `this._onExit.fire(...)`, so any time a terminal is disposed while flushing (which is exactly what `TerminalTaskSystem.terminate()` does), `onExit` never fires.

With `onExit` never firing, my #[ref] fallback to `onDisposed` made the restart succeed — but it also created a new race:

1. `terminate()` resolves *early* via `onDisposed` (fires synchronously inside `terminal.dispose()`).
2. `_restart()` calls `run()`, which installs the **new** `_activeTasks[mapKey]` entry.
3. Later, the real `onExit` fires, and the original `_executeWatchingCommand`/`_executeCommand` `onExit` listener calls `_removeFromActiveTasks(task)`, **wiping the brand-new entry**.

## Fix

Two changes:

1. **`terminalInstance.ts`** — Replace #[ref]'s broad `if (this.isDisposed) return;` with a narrow check **only around the actual crash site** — the `this._scopedInstantiationService.createInstance(TerminalLaunchHelpAction)` call inside `notificationService.notify(...)`. The original #[ref] error came from that one access; with the narrow guard, that crash is still prevented but `_onExit` continues to fire reliably.

2. **`terminalTaskSystem.ts`** — Revert the `terminate()` changes from #[ref]. With `onExit` now firing reliably again, the `onDisposed` fallback is no longer needed; relying solely on `onExit` restores the original ordering invariant that the existing `_executeWatchingCommand` listener depends on.

## Why this fixes both bugs

- **#[ref] (task never restarts):** `onExit` now fires after disposal-during-flush, so `terminate()` resolves and `_restart()` proceeds to `run()`. The watching-command listener also runs and cleans `_activeTasks` first, so `run()`'s "already a task" check passes cleanly.
- **#[ref] (rerun makes one task entry disappear):** With `terminate()` waiting on `onExit` (not `onDisposed`), by the time `_restart()` calls `run()`, every old-terminal `onExit` listener has already fired and noop'd. They can't wipe the new `_activeTasks` entry anymore.
- **#[ref] (`Instant
```

`src/vs/workbench/contrib/tasks/browser/terminalTaskSystem.ts` (modified, +26/-31)

```diff
@@ -473,37 +473,15 @@ export class TerminalTaskSystem extends Disposable implements ITaskSystem {
 			return Promise.resolve<ITaskTerminateResponse>({ success: false, task: undefined });
 		}
 		return new Promise<ITaskTerminateResponse>((resolve, reject) => {
-			const mapKey = task.getMapKey();
-			let resolved = false;
-			// The terminal can be disposed without ever firing `onExit` (the exit event is
-			// skipped when the instance is disposed while flushing its data). Resolve on
-			// whichever of `onExit`/`onDisposed` fires first and remove the task from the
-			// active tasks so callers such as task restart/rerun always proceed to re-run
-			// the task instead of hanging on a promise that never settles.
-			const finish = () => {
-				if (resolved) {
-					return;
-				}
-				resolved = true;
-				onExit.dispose();
-				onDisposedListener.dispose();
-				const terminatedTask = activeTerminal.task;
-				if (this._activeTasks[mapKey] === activeTerminal) {
-					delete this._activeTasks[mapKey];
-				}
-				resolve({ success: true, task: terminatedTask });
-			};
-			const onDisposedListener = terminal.onDisposed(terminal => {
-				this._fireTaskEvent(TaskEvent.terminated(task, terminal.instanceId, terminal.exitReason));
-				finish();
-			});
 			const onExit = terminal.onExit(() => {
+				const terminatedTask = activeTerminal.task;
 				try {
-					this._fireTaskEvent(TaskEvent.terminated(activeTerminal.task, terminal.instanceId, terminal.exitReason));
+					onExit.dispose();
+					this._fireTaskEvent(TaskEvent.terminated(terminatedTask, terminal.instanceId, terminal.exitReason));
 				} catch (error) {
 					// Do nothing.
 				}
-				finish();
+				resolve({ success: true, task: terminatedTask });
 			});
 			terminal.dispose();
 		});
@@ -621,12 +599,15 @@ export class TerminalTaskSystem extends Disposable implements ITaskSystem {
 				return { exitCode: 0 };
 			});
 		}).finally(() => {
-			delete this._activeTasks[mapKey];
+			// Skip if a later run replaced our entry; wiping it would orphan the live task.
+			if (this._activeTasks[mapKey] === activeTask) {
+				delete this._activeTasks[mapKey];
+			}
 		});
 		const lastInstance = this._getInstances(task).pop();
 		const count = lastInstance?.count ?? { count: 0 };
 		count.count++;
-		const activeTask = { task, promise, count };
+		const activeTask: IActiveTerminalData = { task, promise, count };
 		this._activeTasks[mapKey] = activeTask;
 		return promise;
 	}
@@ -980,6 +961,7 @@ export class TerminalTaskSystem extends Disposable implements ITaskSystem {
 			}
 
 			promise = new Promise<ITaskSummary>((resolve, reject) => {
+				const boundTerminal = terminal!;
 				const onExit = terminal!.onExit((terminalLaunchResult) => {
 					const exitCode = typeof terminalLaunchResult === 'number' ? terminalLaunchResult : terminalLaunchResult?.code;
 					onData?.dispose();
@@ -988,7 +970,11 @@ export class TerminalTaskSystem extends Disposable implements ITaskSystem {
 					if (this._busyTasks[mapKey]) {
 						delete this._busyTasks[mapKey];
 					}
-					this._removeFromActiveTasks(task);
+					// Skip if a later run replaced the entry with a different terminal.
+					const cur = this._activeTasks[key];
+					if (cur && cur.terminal === boundTerminal) {
+						this._removeFromActiveTasks(task);
+					}
 					this._fireTaskEvent(TaskEvent.changed());
 					if (terminalLaunchResult !== undefined) {
 						// Only keep a reference to the terminal if it is not being disposed.
@@ -1098,11 +1084,16 @@ export class TerminalTaskSystem extends Disposable implements ITaskSystem {
 				startStopProblemMatcher.processLine(line);
 			});
 			promise = new Promise<ITaskSummary>((resolve, reject) => {
+				const boundTerminal = terminal!;
 				const onExit = terminal!.onExit((terminalLaunchResult) => {
 					const exitCode = typeof terminalLaunchResult === 'number' ? terminalLaunchResult : terminalLaunchResult?.code;
 					onExit.dispose();
 					const key = task.getMapKey();
-					this._removeFromActiveTasks(task);
+					// Skip if a later run replaced the entry with a different terminal.
+					const cur = this._activeTasks[key];
+					if (cur && cur.terminal === boundTerminal) {
+						this._removeFromActiveTasks(task);
+					}
 					this._fireTaskEvent(TaskEvent.changed());
 					if (terminalLaunchResult !== undefined) {
 						// Only keep a reference to the terminal if it is not being disposed.
@@ -1513,7 +1504,11 @@ export class TerminalTaskSystem extends Disposable implements ITaskSystem {
 		// For correct terminal re-use, the task needs to be deleted immediately.
 		// Note that this shouldn't be a problem anymore since user initiated terminal kills are now immediate.
 		const mapKey = terminalData.lastTask;
-		this._removeFromActiveTasks(mapKey);
+		// Skip if a later run replaced the entry with a different terminal.
+		const cur = this._activeTasks[mapKey];
+		if (cur && cur.terminal === terminal) {
+			this._removeFromActiveTasks(mapKey);
+		}
 		if (this._busyTasks[mapKey]) {
 			delete this._busyTasks[mapKey];
 		}
```

`src/vs/workbench/contrib/terminal/browser/terminalInstance.ts` (modified, +5/-7)

```diff
@@ -1710,12 +1710,6 @@ export class TerminalInstance extends Disposable implements ITerminalInstance {
 
 		await this._flushXtermData();
 
-		// The terminal may have been disposed during the flush await (e.g. user
-		// closed the tab). Bail out to avoid using disposed services below.
-		if (this.isDisposed) {
-			return;
-		}
-
 		this._exitCode = parsedExitResult?.code;
 		const exitMessage = parsedExitResult?.message;
 
@@ -1731,6 +1725,11 @@ export class TerminalInstance extends Disposable implements ITerminalInstance {
 		// "Running" state.
 		this._onExit.fire(exitCodeOrError);
 
+		// Bail if disposed during flush; the work below would touch disposed services.
+		if (this.isDisposed) {
+			return;
+		}
+
 		// Only trigger wait on exit when the exit was *not* triggered by the
 		// user (via the `workbench.action.terminal.kill` command).
 		const waitOnExit = this.waitOnExit;
@@ -1762,7 +1761,6 @@ export class TerminalInstance extends Disposable implements ITerminalInstance {
 			if (exitMessage) {
 				const failedDuringLaunch = this._processManager.processState === ProcessState.KilledDuringLaunch;
 				if (failedDuringLaunch || (this._terminalConfigurationService.config.showExitAlert && this.xterm?.lastInputEvent !== /*Ctrl+D*/'\x04')) {
-					// Always show launch failures
 					this._notificationService.notify({
 						message: exitMessage,
 						severity: Severity.Error,
```

### Issue A

```text
Terminal "Rerun Task" button closes the task instead of restarting it

Versión: 1.122.1 (user setup)
Confirmar: 8761a5560cfd65fdd19ce7e2bd18dab5c0a4d84e
Fecha: 2026-05-29T09:25:37+02:00

ElectronBuildId: 13870025

SO: Windows_NT x64 10.0.19045

### Description
The "Rerun Task" button located in the terminal's bottom/status bar (or terminal tab side panel) does not restart the task as expected. Instead, clicking it immediately terminates/closes the active task without triggering a new execution.

1. Run any configured task (e.g., a watch task like `npm run dev` or a simple echo task).
2. Look at the terminal panel or the status indicator for that running task.
3. Click on the "Rerun Task" (icon with the circular arrow) button.
4. Notice that the task is immediately killed/closed, but it never starts up again.

**Expected behavior:** The active task should be terminated and immediately restarted in a new execution.

**Actual behavior:** The task is terminated/closed, and the process completely stops without restarting.
```

---

## P11

### Issue B

```text
TypeError: Cannot read properties of undefined (reading 'profiles')

* Use insiders from yesterday https://builds.code.visualstudio.com/builds/insider?commit=b074b32e5a00d95510b5471393a62c9be38c127e
* Update to the latest version from today based on https://github.com/microsoft/vscode/commit/e7a06c8eabf2915e2c383b1ce6d2b993d90e2e92
* App launch aborts with the above exception in the main process
```

### Fix (pull request)

**fix #[ref]**

```text
fix #[ref]
```

`src/vs/platform/userDataProfile/common/userDataProfile.ts` (modified, +54/-24)

```diff
@@ -253,15 +253,14 @@ export class UserDataProfilesService extends Disposable implements IUserDataProf
 		if (!this._profilesObject) {
 			const defaultProfile = this.createDefaultProfile();
 			const profiles: Array<Mutable<IUserDataProfile>> = [defaultProfile];
-			const profilesToRemove: IUserDataProfile[] = [];
 			try {
 				for (const storedProfile of this.getStoredProfiles()) {
-					if (!storedProfile.name || !isString(storedProfile.name) || !storedProfile.location) {
+					if (this.isInvalidProfile(storedProfile)) {
 						this.logService.warn('Skipping the invalid stored profile', storedProfile.location || storedProfile.name);
 						continue;
 					}
 					const id = basename(storedProfile.location);
-					const profile = toUserDataProfile(
+					profiles.push(toUserDataProfile(
 						id,
 						storedProfile.name,
 						storedProfile.location,
@@ -270,13 +269,7 @@ export class UserDataProfilesService extends Disposable implements IUserDataProf
 							icon: storedProfile.icon,
 							useDefaultFlags: storedProfile.useDefaultFlags,
 						},
-						defaultProfile);
-
-					if (storedProfile.isSystem || this.uriIdentityService.extUri.basename(this.uriIdentityService.extUri.dirname(profile.location)) === 'builtin') {
-						profilesToRemove.push(profile);
-					} else {
-						profiles.push(profile);
-					}
+						defaultProfile));
 				}
 			} catch (error) {
 				this.logService.error(error);
@@ -309,13 +302,29 @@ export class UserDataProfilesService extends Disposable implements IUserDataProf
 				}
 			}
 			this._profilesObject = { profiles, emptyWindows };
-			if (profilesToRemove.length) {
-				this.updateProfiles([], profilesToRemove, [], true);
-			}
 		}
 		return this._profilesObject;
 	}
 
+	private isInvalidProfile(storedProfile: StoredUserDataProfile): boolean {
+		if (!storedProfile.name) {
+			return true;
+		}
+		if (!isString(storedProfile.name)) {
+			return true;
+		}
+		if (!storedProfile.location) {
+			return true;
+		}
+		if (storedProfile.isSystem) {
+			return true;
+		}
+		if (this.uriIdentityService.extUri.basename(this.uriIdentityService.extUri.dirname(storedProfile.location)) === 'builtin') {
+			return true;
+		}
+		return false;
+	}
+
 	private createDefaultProfile() {
 		const defaultProfile = toUserDataProfile('__default__profile__', localize('defaultProfile', "Default"), this.environmentService.userRoamingDataHome, this.profilesCacheHome);
 		return { ...defaultProfile, extensionsResource: this.getDefaultProfileExtensionsLocation() ?? defaultProfile.extensionsResource, isDefault: true };
@@ -521,19 +530,40 @@ export class UserDataProfilesService extends Disposable implements IUserDataProf
 	}
 
 	async cleanUp(): Promise<void> {
-		if (await this.fileService.exists(this.profilesHome)) {
-			const systemProfilesFolder = this.uriIdentityService.extUri.joinPath(this.profilesHome, 'builtin');
-			if (await this.fileService.exists(systemProfilesFolder)) {
-				try {
-					await this.fileService.del(systemProfilesFolder, { recursive: true });
-				} catch (error) {
-					this.logService.error(error);
+		try {
+			if (await this.fileService.exists(this.profilesHome)) {
+				const systemProfilesFolder = this.uriIdentityService.extUri.joinPath(this.profilesHome, 'builtin');
+				if (await this.fileService.exists(systemProfilesFolder)) {
+					try {
+						await this.fileService.del(systemProfilesFolder, { recursive: true });
+					} catch (error) {
+						this.logService.error(error);
+					}
 				}
+				const stat = await this.fileService.resolve(this.profilesHome);
+				await Promise.all((stat.children || [])
+					.filter(child => child.isDirectory && this.profiles.every(p => !this.uriIdentityService.extUri.isEqual(p.location, child.resource)))
+					.map(child => this.fileService.del(child.resource, { recursive: true })));
 			}
-			const stat = await this.fileService.resolve(this.profilesHome);
-			await Promise.all((stat.children || [])
-				.filter(child => child.isDirectory && this.profiles.every(p => !this.uriIdentityService.extUri.isEqual(p.location, child.resource)))
-				.map(child => this.fileService.del(child.resource, { recursive: true })));
+		} catch (error) {
+			this.logService.error('Error deleting redundant profile folders', error);
+		}
+
+		try {
+			const existing = this.getStoredProfiles();
+			const valid: StoredUserDataProfile[] = [];
+			for (const storedProfile of this.getStoredProfiles()) {
+				if (this.isInvalidProfile(storedProfile)) {
+					this.logService.warn(`Invalid user data profile found: ${storedProfile.name}`);
+				} else {
+					valid.push(storedProfile);
+				}
+			}
+			if (existing.length !== valid.length) {
+				this.saveStoredProfiles(valid);
+			}
+		} catch (error) {
+			this.logService.error('Error removing invalid stored profiles', error);
 		}
 	}
```

### Issue A

```text
Updating VS Code Insiders causes insiders to crash while restarting

On windows when I update VS Code it closes all windows but never reopens them, looking at the logs I see the following:
```

---

## P12

### Issue B

```text
Agents Window: Custom agents disappear from dropdown after sending a message

## Bug Description

Custom agents defined in `.github/agents/*.agent.md` appear in the Agents window dropdown when starting a new session, but **disappear immediately after pressing Enter** to send the first prompt. The dropdown reverts to the default agents (Copilot, Claude) while the session is running.

The same custom agents work perfectly in the **Chat view** (`@agent` mentions) — this issue is specific to the Agents window.

## Steps to Reproduce

1. Open VS Code with a workspace containing `.github/agents/*.agent.md` files
2. Open the Agents window (`Chat: Open Agents Window` or `code --agents`)
3. Start a new session and select the workspace folder
4. Observe: custom agents appear in the agent dropdown ✅
5. Select a custom agent from the dropdown
6. Type a prompt and press Enter
7. Observe: the agent dropdown resets to default agents — all custom agents disappear ❌

## Expected Behavior

Custom agents should remain available in the dropdown throughout the session. The selected custom agent should persist and be used for the session.

## Actual Behavior

After pressing Enter to send a message, the agent dropdown resets to the default agent list (Copilot, Claude, etc.). The custom workspace agents are no longer available in the dropdown for the running session.

## Environment

- **VS Code version**: 1.124.0
- **OS**: macOS 26.5 (arm64, Apple Silicon)
- **Agent files**: 12 custom agents in `.github/agents/` (all with valid YAML frontmatter)
- **Workspace**: Multi-repo workspace with sentinel file at root

## Agent Configuration Details

All 12 agent files have valid YAML frontmatter with `description`, `tools`, and `model` fields. File sizes range from 2.2KB to 50KB. The largest has a `tools` field with ~80 explicit tool references (3,385 bytes on that single YAML line).

Example frontmatter (working in Chat view):

## Potentially Related

- #[ref] — Reports that opening a new session resets agent/model/MCP selections in a running session. This issue is different: the reset happens **within the same session** after sending the first message.

## Additional Context

- Agents work flawlessly in the Chat view (sidebar) via `@agent` mentions
- The agents appear correctly in the dropdown *before* sending — they are being discovered and parsed fine
- The issue seems to be that session initialization (on message send) clobbers the customization/agent state
- Tested with 12 agents ranging from simple (4 tools) to complex (80 tools) — all disappear simultaneously
```

### Fix (pull request)

**AgentHost - restore changesets when reloading the window**

```text
Fixes #[ref], #[ref]
```

`src/vs/sessions/contrib/providers/agentHost/browser/baseAgentHostSessionsProvider.ts` (modified, +33/-0)

```diff
@@ -2987,6 +2987,39 @@ export abstract class BaseAgentHostSessionsProvider extends Disposable implement
 		this._seedRunningConfigFromState(sessionId, state);
 		this._applySessionMetaFromState(sessionId, state);
 		this._applyChatCatalogFromState(sessionId, state);
+
+		if (!previous) {
+			// This is the first time we've seen this session and the initial
+			// list of changesets are included in the state, so we use that to
+			// initialize the changeset catalogue.v Subsequent updates will be
+			// handled by handling the ActionType.SessionChangesetsChanged
+			// action.
+			this._applyChangesetsFromState(sessionId, state);
+		}
+	}
+
+	/**
+	 * Seed the cached adapter's changeset catalogue from an AHP
+	 * {@link SessionState}. The catalogue otherwise only flows in via the live
+	 * `SessionChangesetsChanged` action, which the host emits only when entries
+	 * are added or removed. On restore (e.g. after a reload) nothing mutates, so
+	 * that action never fires and the catalogue would stay empty. The restored
+	 * `SessionState` snapshot carries the persisted `changesets`, so apply it
+	 * here to surface the catalogue immediately.
+	 */
+	private _applyChangesetsFromState(sessionId: string, state: SessionState): void {
+		if (state.changesets === undefined) {
+			return;
+		}
+		const rawId = this._rawIdFromChatId(sessionId);
+		if (!rawId) {
+			return;
+		}
+		const cached = this._sessionCache.get(rawId);
+		if (!cached) {
+			return;
+		}
+		cached.updateChangesets(state.changesets);
 	}
 
 	/**
```

### Issue A

```text
Agents window: Changes view/modal shows no diffs when opening a session (possible race during session restore)

Summary:
When opening a session in the Agents window the header shows there are changes, but the Changes view (right side) and the changes modal show no diffs. This appears intermittent and may be a race condition when a session is being restored.

1. Have VS Code open.
2. Open the session in the Agents window.
3. Search for a session that was open in VS Code and open it in Agents.
4. Observe the changes indicator in the header at the top showing there are changes.
5. The Changes view (right side) shows nothing.
6. Click the changes in the header to open the modal — the modal shows no changes.

Expected:
The Changes view and the changes modal should display the diffs corresponding to the header indicator.

Actual:
No changes are shown in the Changes view or modal despite the header indicating changes.

Additional details / context:
- This is intermittent and not reliably reproducible. I suspect a race condition when a session is being restored.
- This was discussed in Slack and is related to an earlier issue where changes are missing: #[ref]
- There are logs attached to the related issue, but recent logs may help reproduce — previous logs were a bit stale.

Please investigate potential race conditions during session restore that could cause the Agents window to fail to populate the changes view/modal.

[View original Slack conversation](https://vscodeteam.slack.com/archives/C09MVCZKLP4/p1782496034381059?thread_ts=1782496034.381059&cid=C09MVCZKLP4)
```

---

## P13

### Issue B

```text
Two subagents can't use ask_questions at the same time

From #[ref]

- Run a query like `Run two subagents and ask both of them to use the askquestions tool to ask a test question. I'm just testing this functionality.`
- One question carousel appears
- Then it is suddenly replaced by the second one

The first ask question tool call got skipped, I only get to answer the second one. Subagents should be able to ask questions independently and all get their answers. The questions should be queued. 

Bonus points, annotate the question carousel with which subagent it's associated with.
```

### Fix (pull request)

**support multiple questions coming in for chat**

```text
fix #[ref]

Singleton carousel widget → `DisposableMap` of carousels keyed by `resolveId`. New ones append instead of replacing. Clearing targets a specific carousel by `resolveId`. CSS stacks them vertically with a gap.

https://github.com/user-attachments/assets/3a1e6144-939e-4e85-87da-32ae66f54699
```

`src/vs/workbench/contrib/chat/browser/widget/chatContentParts/media/chatQuestionCarousel.css` (modified, +3/-0)

```diff
@@ -31,6 +31,9 @@
 .interactive-session .interactive-input-part > .chat-question-carousel-widget-container {
 	width: 100%;
 	position: relative;
+	display: flex;
+	flex-direction: column;
+	gap: 8px;
 }
 
 /* container and header */
```

`src/vs/workbench/contrib/chat/browser/widget/chatListRenderer.ts` (modified, +3/-2)

```diff
@@ -2178,8 +2178,9 @@ export class ChatListItemRenderer extends Disposable implements ITreeRenderer<Ch
 			// Remove from pending carousels
 			this.removeCarouselFromTracking(context, part);
 
-			// Clear from input part (always clear on submit, no response check needed)
-			widget?.input.clearQuestionCarousel();
+			// Clear from input part (clear only the submitted carousel by its key)
+			const carouselKey = carousel.resolveId ?? `${responseId}_${context.contentIndex}`;
+			widget?.input.clearQuestionCarousel(undefined, carouselKey);
 		};
 
 		// If carousel is already used or response is complete/canceled, render summary inline in the list
```

`src/vs/workbench/contrib/chat/browser/widget/input/chatInputPart.ts` (modified, +72/-47)

```diff
@@ -22,7 +22,7 @@ import { Emitter, Event } from '../../../../../../base/common/event.js';
 import { Iterable } from '../../../../../../base/common/iterator.js';
 import { KeyCode } from '../../../../../../base/common/keyCodes.js';
 import { Lazy } from '../../../../../../base/common/lazy.js';
-import { Disposable, DisposableStore, IDisposable, MutableDisposable, toDisposable } from '../../../../../../base/common/lifecycle.js';
+import { Disposable, DisposableMap, DisposableStore, IDisposable, MutableDisposable, toDisposable } from '../../../../../../base/common/lifecycle.js';
 import { ResourceSet } from '../../../../../../base/common/map.js';
 import { MarshalledId } from '../../../../../../base/common/marshallingIds.js';
 import { Schemas } from '../../../../../../base/common/network.js';
@@ -89,7 +89,6 @@ import { ChatAgentLocation, ChatConfiguration, ChatModeKind, validateChatMode }
 import { IChatEditingSession, IModifiedFileEntry, ModifiedFileEntryState } from '../../../common/editing/chatEditingService.js';
 import { ILanguageModelChatMetadata, ILanguageModelChatMetadataAndIdentifier, ILanguageModelsService } from '../../../common/languageModels.js';
 import { IChatModelInputState, IChatRequestModeInfo, IInputModel } from '../../../common/model/chatModel.js';
-import { ChatQuestionCarouselData } from '../../../common/model/chatProgressTypes/chatQuestionCarouselData.js';
 import { getChatSessionType } from '../../../common/model/chatUri.js';
 import { IChatResponseViewModel, isResponseVM } from '../../../common/model/chatViewModel.js';
 import { IChatAgentService } from '../../../common/participants/chatAgents.js';
@@ -211,10 +210,9 @@ export class ChatInputPart extends Disposable implements IHistoryNavigationWidge
 	private _workingSetCollapsed = observableValue('chatInputPart.workingSetCollapsed', true);
 	private _stableInputPartWidth = observableValue('chatInputPart.stableInputPartWidth', 0);
 	private readonly _chatInputTodoListWidget = this._register(new MutableDisposable<ChatTodoListWidget>());
-	private readonly _chatQuestionCarouselWidget = this._register(new MutableDisposable<ChatQuestionCarouselPart>());
-	private readonly _chatQuestionCarouselDisposables = this._register(new DisposableStore());
-	private _currentQuestionCarouselResponseId: string | undefined;
-	private _currentQuestionCarouselSessionResource: URI | undefined;
+	private readonly _chatQuestionCarouselWidgets = this._register(new DisposableMap<string, ChatQuestionCarouselPart>());
+	private readonly _questionCarouselResponseIds = new Map<string, string>();
+	private readonly _questionCarouselSessionResources = new Map<string, URI>();
 	private _hasQuestionCarouselContextKey: IContextKey<boolean> | undefined;
 	private readonly _chatEditingTodosDisposables = this._register(new DisposableStore());
 	private _lastEditingSessionResource: URI | undefined;
@@ -1919,7 +1917,16 @@ export class ChatInputPart extends Disposable implements IHistoryNavigationWidge
 			this.refreshChatSessionPickers();
 			this.tryUpdateWidgetController();
 			this.updateContextUsageWidget();
-			if (this._currentQuestionCarouselSessionResource && (!e.currentSessionResource || !isEqual(this._currentQuestionCarouselSessionResource, e.currentSessionResource))) {
+			let hasMatchingResource = false;
+			if (e.currentSessionResource) {
+				for (const r of this._questionCarouselSessionResources.values()) {
+					if (isEqual(r, e.currentSessionResource)) {
+						hasMatchingResource = true;
+						break;
+					}
+				}
+			}
+			if (this._questionCarouselSessionResources.size > 0 && (!e.currentSessionResource || !hasMatchingResource)) {
 				this.clearQuestionCarousel();
 			}
 
@@ -2579,60 +2586,74 @@ export class ChatInputPart extends Disposable implements IHistoryNavigationWidge
 
 	renderQuestionCarousel(carousel: IChatQuestionCarousel, context: IChatContentPartRenderContext, options: IChatQuestionCarouselOptions): ChatQuestionCarouselPart {
 
-		if (this._chatQuestionCarouselWidget.value) {
-			const existingCarousel = this._chatQuestionCarouselWidget.value;
-			const existingResolveId = existingCarousel.carousel.resolveId;
-			if (existingResolveId && carousel.resolveId && existingResolveId === carousel.resolveId) {
-				return existingCarousel;
-			}
+		const carouselKey = carousel.resolveId ?? `${isResponseVM(context.element) ? context.element.requestId : ''}_${context.contentIndex}`;
 
-			// Complete the old carousel's completion promise as skipped before clearing
-			// This prevents the askQuestions tool from hanging when parallel subagents invoke it
-			const oldCarousel = existingCarousel.carousel;
-			if (oldCarousel instanceof ChatQuestionCarouselData && !oldCarousel.completion.isSettled) {
-				oldCarousel.completion.complete({ answers: undefined });
-			}
-
-			this.clearQuestionCarousel();
+		// If a carousel with the same key already exists, return it
+		const existing = this._chatQuestionCarouselWidgets.get(carouselKey);
+		if (existing) {
+			return existing;
 		}
 
-		// track the response id and session
-		this._currentQuestionCarouselResponseId = isResponseVM(context.element) ? context.element.requestId : undefined;
-		this._currentQuestionCarouselSessionResource = isResponseVM(context.element) ? context.element.sessionResource : undefined;
+		// Track the response id and session for this carousel
+		if (isResponseVM(context.element)) {
+			this._questionCarouselResponseIds.set(carouselKey, context.element.requestId);
+			this._questionCarouselSessionResources.set(carouselKey, context.element.sessionResource);
+		}
 
-		const part = this._chatQuestionCarouselDisposables.add(
-			this.instantiationService.createInstance(ChatQuestionCarouselPart, carousel, context, options)
-		);
-		this._chatQuestionCarouselWidget.value = part;
+		const part = this.instantiationService.createInstance(ChatQuestionCarouselPart, carousel, context, options);
+		this._chatQuestionCarouselWidgets.set(carouselKey, part);
 		this._hasQuestionCarouselContextKey?.set(true);
 
-		dom.clearNode(this.chatQuestionCarouselContainer);
 		dom.append(this.chatQuestionCarouselContainer, part.domNode);
 
 		return part;
 	}
 
-	clearQuestionCarousel(responseId?: string): void {
-		if (responseId && this._currentQuestionCarouselResponseId !== responseId) {
-			return;
+	clearQuestionCarousel(responseId?: string, resolveId?: string): void {
+		if (resolveId !== undefined) {
+			// Remove a specific carousel by resolveId
+			const part = this._chatQuestionCarouselWidgets.get(resolveId);
+			if (part) {
+				part.domNode.remove();
+				this._chatQuestionCarouselWidgets.deleteAndDispose(resolveId);
+			}
+			this._questionCarouselResponseIds.delete(resolveId);
+			this._questionCarouselSessionResources.delete(resolveId);
+		} else if (responseId !== undefined) {
+			// Remove all carousels associated with a given responseId
+			for (const [key, rid] of this._questionCarouselResponseIds) {
+				if (rid === responseId) {
+					const part = this._chatQuestionCarouselWidgets.get(key);
+					if (part) {
+						part.domNode.remove();
+						this._chatQuestionCarouselWidgets.deleteAndDispose(key);
+					}
+					this._questionCarouselResponseIds.delete(key);
+					this._questionCarouselSessionResources.delete(key);
+				}
+			}
+		} else {
+			// Clear all carousels
+			this._chatQuestionCarouselWidgets.clearAndDisposeAll();
+			this._questionCarouselResponseIds.clear();
+			this._questionCarouselSessionResources.clear();
+			dom.clearNode(this.chatQuestionCarouselContainer);
 		}
-		this._chatQuestionCarouselDisposables.clear();
-		this._chatQuestionCarouselWidget.clear();
-		this._currentQuestionCarouselResponseId = undefined;
-		this._currentQuestionCarouselSessionResource = undefined;
-		this._hasQuestionCarouselContextKey?.set(false);
-		dom.clearNode(this.chatQuestionCarouselContainer);
-	}
-	get questionCarouselResponseId(): string | undefined {
-		return this._currentQuestionCarouselResponseId;
+		this._hasQuestionCarouselContextKey?.set(this._chatQuestionCarouselWidgets.size > 0);
 	}
 
 	get questionCarousel(): ChatQuestionCarouselPart | undefined {
-		return this._chatQuestionCarouselWidget.value;
+		// Return the focused carousel, or the first one
+		for (const part of this._chatQuestionCarouselWidgets.values()) {
+			if (part.hasFocus()) {
+				return part;
+			}
+		}
+		return this._chatQuestionCarouselWidgets.size > 0 ? this._chatQuestionCarouselWidgets.values().next().value : undefined;
 	}
 
 	focusQuestionCarousel(): boolean {
-		const carousel = this._chatQuestionCarouselWidget.value;
+		const carousel = this.questionCarousel;
 		if (carousel) {
 			carousel.focus();
 			return true;
@@ -2641,17 +2662,21 @@ export class ChatInputPart extends Disposable implements IHistoryNavigationWidge
 	}
 
 	isQuestionCarouselFocused(): boolean {
-		const carousel = this._chatQuestionCarouselWidget.value;
-		return carousel?.hasFocus() ?? false;
+		for (const part of this._chatQuestionCarouselWidgets.values()) {
+			if (part.hasFocus()) {
+				return true;
+			}
+		}
+		return false;
 	}
 
 	navigateToPreviousQuestion(): boolean {
-		const carousel = this._chatQuestionCarouselWidget.value;
+		const carousel = this.questionCarousel;
 		return carousel?.navigateToPreviousQuestion() ?? false;
 	}
 
 	navigateToNextQuestion(): boolean {
-		const carousel = this._chatQuestionCarouselWidget.value;
+		const carousel = this.questionCarousel;
 		return carousel?.navigateToNextQuestion() ?? false;
 	}
```

### Issue A

```text
Parallel ask_question calls will cancel the first call

Testing #[ref]

1. Ask the model to have two subagents to ask_questions in parallel--I can imagine this could happen naturally with multiple research subagents
2. The first question widget will appear (you can see this very briefly at 0:10 in the video)
3. The second question will take its place
4. The first question response will have been cancelled

https://github.com/user-attachments/assets/eb9a2fd8-aeea-4a8d-be5c-c1729e4e5101
```

---

## P14

### Issue B

```text
Modern UI: `tab.activeBorder` color customization not respected

### Description

Modern UI:

Original UI:

### Issue Details

Item|Value
---|---
Issue Category|Bug
Target|Visual Studio Code - Insiders
VS Code Version|Code - Insiders 1.129.0-insider (e7b83d54552fa9cb419c63fb24bde66f70addb60, 2026-07-10T04:24:25Z)
OS Version|Windows_NT x64 10.0.26200
```

### Fix (pull request)

**Fix Modern UI editor tab decoration color on full label**

```text
Fixes #[ref]

## Summary

With Modern UI (`workbench.experimental.modernUI`) enabled, file decoration colors (e.g. git modified / problem colors) no longer tint the editor tab **filename**. Badges still show the decoration color, but the label text is forced to the normal foreground.

Root cause: Modern UI style overrides in `tabs.css` set:

```css
.tab.active .tab-label a { color: var(--vscode-foreground) !important; }
.tab:not(.active) .tab-label a { color: color-mix(...) !important; }
```

Those rules override the decoration color class applied to `.monaco-icon-label` (`monaco-decoration-itemColor-*`), so only badge `::after` colors remain visible.

## Changes

- Exclude labels that carry a `monaco-decoration-itemColor-*` class from the forced Modern UI tab label colors.
- Explicitly inherit the decoration color onto the label name, description, and highlighted label so the **entire** tab label is tinted, matching classic UI.

## How to Test

1. Enable `"workbench.experimental.modernUI": true`.
2. Ensure `"workbench.editor.decorations.colors": true` (default).
3. Open a git-modified file (and/or a file with problems) so the tab has decoration badges.
4. Compare the active/inactive tab label text color with Modern UI off.

Before: filename stays normal foreground; only badges are decoration-colored.
After: the full tab label text uses the decoration color, same as classic UI.
```

`src/vs/workbench/contrib/styleOverrides/browser/media/tabs.css` (modified, +13/-2)

```diff
@@ -196,15 +196,26 @@
  * Dim the foreground of inactive tabs so the active tab reads as the clear
  * focal point. The active tab keeps the full `--vscode-foreground` colour
  * (paired with the stronger active background above).
+ *
+ * Skip labels that carry a file-decoration color class so git/problem
+ * decoration colors still apply to the entire tab label (name + description),
+ * matching classic UI behavior. See #[ref]
  */
-.style-override .part.editor > .content .editor-group-container > .title .tabs-container > .tab:not(.active) .tab-label a {
+.style-override .part.editor > .content .editor-group-container > .title .tabs-container > .tab:not(.active) .tab-label:not([class*="monaco-decoration-itemColor"]) a {
 	color: color-mix(in srgb, var(--vscode-foreground) 50%, transparent) !important;
 }
 
-.style-override .part.editor > .content .editor-group-container > .title .tabs-container > .tab.active .tab-label a {
+.style-override .part.editor > .content .editor-group-container > .title .tabs-container > .tab.active .tab-label:not([class*="monaco-decoration-itemColor"]) a {
 	color: var(--vscode-foreground) !important;
 }
 
+/* Ensure decoration color cascades to every part of the tab label. */
+.style-override .part.editor > .content .editor-group-container > .title .tabs-container > .tab .tab-label[class*="monaco-decoration-itemColor"] a,
+.style-override .part.editor > .content .editor-group-container > .title .tabs-container > .tab .tab-label[class*="monaco-decoration-itemColor"] .label-description,
+.style-override .part.editor > .content .editor-group-container > .title .tabs-container > .tab .tab-label[class*="monaco-decoration-itemColor"] .monaco-highlighted-label {
+	color: inherit !important;
+}
+
 /*
  * Settings switcher tabs (User / Remote / Workspace / Folder) in the Settings
  * editor header. These are action-bar items whose active state is drawn as a
```

### Issue A

```text
Modern UI: Editor tab decoration color doesn't get applied to entire tab label

### Description

Modern UI:

Original UI:

### Issue Details

Item|Value
---|---
Issue Category|Bug
Target|Visual Studio Code - Insiders
VS Code Version|Code - Insiders 1.129.0-insider (e7b83d54552fa9cb419c63fb24bde66f70addb60, 2026-07-10T04:24:25Z)
OS Version|Windows_NT x64 10.0.26200
```

---

## P15

### Issue B

```text
Copilot Chat side-panel input font is too small and cannot be independently resized

Title:
Copilot Chat side-panel input font is too small and cannot be independently resized

VS Code 1.125.1 on Linux (x64)
GitHub Copilot Chat installed

Problem:
The Copilot Chat input box in the right-side panel is too small to comfortably use. The text in the dialog/input box is much smaller than the editor text and is difficult to read.

What I expected:
I expected the chat input box font to be independently adjustable, or at least for the panel chat input to respect the configured chat font settings.

What happened:
- Changing chat.fontSize did not reliably enlarge the side-panel input box.
- Changing chat.editor.fontSize affects Chat-in-Editor mode, not the side-panel input.
- Changing window.zoomLevel enlarges the entire UI, which is too broad and makes the rest of the workspace less usable.
- The side-panel input remains too small compared with the rest of the interface.

Repro steps:
1. Open VS Code.
2. Open Copilot Chat in the right-side panel.
3. Try adjusting chat.fontSize and chat.editor.fontSize in settings.
4. Observe that the side-panel input remains too small or behaves inconsistently.
5. Try window.zoomLevel and observe that it affects the entire UI, not just the chat input.

Impact:
This makes the chat input uncomfortable or nearly unusable for long sessions and forces undesirable global UI zoom changes.

Environment:
- Linux
- VS Code 1.125.1
- Copilot Chat side panel
- Workspace-specific and user settings were tested
- .vscode/settings.json was also checked

Notes:
The issue appears to be that the side-panel chat input does not have an independently supported font-size control in this build.
```

### Fix (pull request)

**Adjust chat input editor min height calculations**

```text
Fixes #[ref]
```

`src/vs/workbench/contrib/chat/browser/widget/input/chatInputPart.ts` (modified, +6/-1)

```diff
@@ -375,6 +375,7 @@ export class ChatInputPart extends Disposable implements IHistoryNavigationWidge
 
 	private readonly inputEditorMaxHeight: number;
 	private readonly inputEditorMinHeight: number | undefined;
+	private readonly singleLineInputEditorHeight: number;
 	private inputEditorHeight: number = 0;
 	private _maxHeight: number | undefined;
 	private container!: HTMLElement;
@@ -766,6 +767,7 @@ export class ChatInputPart extends Disposable implements IHistoryNavigationWidge
 
 		this.inputEditorMaxHeight = this.options.renderStyle === 'compact' ? INPUT_EDITOR_MAX_HEIGHT / 3 : INPUT_EDITOR_MAX_HEIGHT;
 		const padding = this.options.renderStyle === 'compact' ? INPUT_EDITOR_PADDING.compact : INPUT_EDITOR_PADDING.default;
+		this.singleLineInputEditorHeight = INPUT_EDITOR_LINE_HEIGHT + padding.top + padding.bottom;
 		this.inputEditorMinHeight = this.options.inputEditorMinLines ? this.options.inputEditorMinLines * INPUT_EDITOR_LINE_HEIGHT + padding.top + padding.bottom : undefined;
 
 		this.inputEditorHasText = ChatContextKeys.inputHasText.bindTo(contextKeyService);
@@ -4564,7 +4566,10 @@ export class ChatInputPart extends Disposable implements IHistoryNavigationWidge
 		const currentEditorHeight = this.previousInputEditorDimension?.height ?? 0;
 		const nonEditorHeight = Math.max(0, this.height.get() - currentEditorHeight);
 		const budgetForEditor = this._maxHeight - nonEditorHeight;
-		return Math.min(this.inputEditorMaxHeight, Math.max(0, budgetForEditor));
+
+		// Floor the budget so the editor keeps at least one usable line. See #[ref].
+		const minEditorHeight = this.inputEditorMinHeight ?? this.singleLineInputEditorHeight;
+		return Math.max(minEditorHeight, Math.min(this.inputEditorMaxHeight, Math.max(0, budgetForEditor)));
 	}
 
 	private previousInputEditorDimension: IDimension | undefined;
```

### Issue A

```text
Chat input box shrinks too much when maximizing and minimizing the chat view

I have the chat viewlet in the bottom pane next to the terminal. When I maximize it and minimize again the input box shrinks to much and I can't type in it anymore

Maximized:

Minimized:
```

---

## P16

### Issue B

```text
Keyboard focus indicator has insufficient colour contrast (<3:1) on context menus in Light 2026:A11y_VisualStudioCode_Integrated browser_Context menus_NonTextContrast

## GitHub Tags
#A11yTCS;#Visual Studio Code Client; #SH_Integrated browser features_Win32_JUNE2026;#DesktopApp;#FTP;#Win32;#A11ySev2;#A11yMAS;#WCAG1.4.11; #External:Chromium;
#eDAD:3P:Bug525612746; #ThirdParty; #ResolvedByTT; #External; #NonTextContrast;

## Issue Subcategory 
Focus indicator low contrast 

## User Experience 
Keyboard users with low vision cannot see where focus is located, making keyboard navigation essentially unusable. They cannot determine which element will receive their next action. 

## Repro Steps 
Open VS Code > Open Integrated browser > Open Context menus > Observe the issue: Keyboard focus indicator has insufficient colour contrast (
```

### Fix (pull request)

**Update hover color for Light 2026 theme**

```text
<!-- Thank you for submitting a Pull Request. Please:
* Read our Pull Request guidelines:
  https://github.com/microsoft/vscode/wiki/How-to-Contribute#pull-requests
* Associate an issue with the Pull Request.
* Ensure that the code is up-to-date with the `main` branch.
* Include a description of the proposed changes and how to test them.
-->
This pull request addresses #[ref]. It makes a minor update to the `2026-light.json` theme file, specifically adjusting the hover background color for toolbars to improve visual consistency.

- Theme adjustment:
  * Changed the `toolbar.hoverBackground` color from `#E3E3E5` to a semi-transparent black (`#0000001F`) in `2026-light.json`.
  
**Visual Changes (Hover + Selection States):**

https://github.com/user-attachments/assets/826438a7-b01d-4906-b62c-4ab567e0cd8b
```

`extensions/theme-defaults/themes/2026-light.json` (modified, +1/-1)

```diff
@@ -192,7 +192,7 @@
 		"statusBarItem.prominentBackground": "#0069CCDD",
 		"statusBarItem.prominentForeground": "#FFFFFF",
 		"statusBarItem.prominentHoverBackground": "#0069CC",
-		"toolbar.hoverBackground": "#E3E3E5",
+		"toolbar.hoverBackground": "#0000001F",
 		"toolbar.activeBackground": "#D6D6D8",
 		"tab.activeBackground": "#FFFFFF",
 		"tab.activeForeground": "#202020",
```

### Issue A

```text
Browser: Poor contrast in URL bar dropdown buttons

How to repro:
* In VS Code Insiders, open the command palette (Ctrl+Shift+P) and run the command "Open Integrated Browser" to open the browser. (Or as another option, open it with View > Browser).
* Enter a search query into the URL bar, such as "Hello World":
 
* 🐛 Hover over the gear icon and notice that there isn't good contrast between the color of the gear and the color of the background:
```

---

## P17

### Issue B

```text
Chronicle: SQLite store is unreliable on SSH-Remote workspaces

## Problem

The chronicle local store uses SQLite for persistence. On SSH-Remote workspaces (Linux), SQLite encounters cascading failures due to network filesystems not providing the POSIX locking guarantees that SQLite requires.

The failure pattern is:
1. Initial locking protocol errors or disk I/O errors
2. Escalates to database disk image is malformed
3. Then file is not a database (corruption is now permanent)
4. All subsequent flush operations fail until the database file is deleted

This disproportionately affects heavy users in remote development scenarios — exactly the cohort most reliant on session history.

## Observed error categories (flush operation)

- database disk image is malformed — persistent corruption
- file is not a database — corruption past recovery
- locking protocol — concurrent access on non-POSIX FS
- cannot rollback - no transaction is active — state desync
- database is locked — contention

## Suggested mitigations

1. **Detect remote filesystem** and switch to WAL mode or a non-SQLite fallback (e.g., append-only JSON log) for workspaces where POSIX locking is not guaranteed
2. **Auto-recover from corruption** — detect malformed DB at init and recreate (with optional backup of raw data)
3. **Add retry with backoff** for transient locking errors before failing the flush

## Environment

Primarily affects: Linux + SSH-Remote (vscode-server)
Also observed in smaller numbers: Linux + tunnel connections
```

### Fix (pull request)

**Fix Chronicle session store corruption on remote (SSH/network FS) workspaces**

```text
Fixes #[ref]

### Problem

On SSH-Remote (and other network-filesystem) workspaces, the Chronicle SQLite
session store could become permanently corrupted. The store opens in WAL journal
mode, which requires POSIX `fcntl` byte-range locking plus shared-memory
(`-wal`/`-shm`) sidecar files. Network filesystems (NFS/SMB/sshfs) don't reliably
honour these guarantees, leading to a cascade:

- locking-protocol errors → `database disk image is malformed`
- → `file is not a database` (permanent, unrecoverable in place)

There was no corruption detection or recovery, and failed background flushes
silently dropped their writes, so session history was lost with no path back to
a healthy state.

### Fix

A cheap, layered approach — no thread-blocking, no app-level retry loops:

1. **Remote-aware journal mode.** When the workspace is remote
   (`!!env.remoteName`), open the DB with `journal_mode = DELETE`,
   `synchronous = NORMAL`, and a longer `busy_timeout = 10000`. A rollback
   journal avoids the WAL shared-memory/locking requirements that network
   filesystems can't satisfy. Local workspaces keep WAL.

2. **Corruption auto-recovery.** `ensureDb()` detects known corruption markers
   (`malformed`, `file is not a database`, `disk image`, `disk i/o error`),
   deletes the DB and its `-wal`/`-shm`/`-journal` sidecars, and recreates the
   file once before giving up.

3. **Flush re-queue.** When a periodic flush transaction fails, the buffered
   sessions/files/refs/turns are re-queued instead of dropped, so they retry on
   the next interval. Lock contention is handled by SQLite's native
   `busy_timeout`, not by blocking the extension host.

All storage failures remain isolated to the background tracker / SQL-tool layers
(telemetry + retry); 

### Changes

- `platform/chronicle/node/sessionStore.ts` — remote-aware pragmas, corruption
  detection + one-shot recreate, sidecar cleanup.
- `platform/chronicle/common/sessionStore.ts` — new `SessionStoreOptions { remote? }`.
- `extension/extension/vscode-node/services.ts` — pass `{ remote: !!env.remoteName }`.
- `extension/chronicle/vscode-node/sessionStoreTracker.ts` — re-queue failed flushes.
```

`extensions/copilot/src/extension/chronicle/vscode-node/sessionStoreTracker.ts` (modified, +23/-0)

```diff
@@ -465,11 +465,34 @@ export class SessionStoreTracker extends Disposable implements IExtensionContrib
 			}
 		} catch (err) {
 
+			// The flush failed (e.g. a transient lock or I/O error on a network
+			// filesystem). Re-queue the swapped-out operations so the next flush
+			// retries them instead of silently dropping the writes. Writes that
+			// arrived during this flush take precedence on a per-session basis.
+			this._requeueFailedFlush(sessionsToFlush, filesToFlush, refsToFlush, turnsToFlush);
+
 			this._telemetryService.sendMSFTTelemetryErrorEvent('chronicle.localStore', {
 				operation: 'flush',
 				success: 'false',
 				error: err instanceof Error ? err.message.substring(0, 100) : 'unknown',
 			}, { opsCount: totalOps });
 		}
 	}
+
+	/**
+	 * Restore operations from a failed flush back into the buffer so they are
+	 * retried on the next flush. Sessions are only restored when no newer upsert
+	 * for the same session has been buffered since the flush started.
+	 */
+	private _requeueFailedFlush(sessions: SessionRow[], files: FileRow[], refs: RefRow[], turns: TurnRow[]): void {
+		for (const session of sessions) {
+			if (!this._buffer.sessions.has(session.id)) {
+				this._buffer.sessions.set(session.id, session);
+			}
+		}
+
+		this._buffer.files = files.concat(this._buffer.files);
+		this._buffer.refs = refs.concat(this._buffer.refs);
+		this._buffer.turns = turns.concat(this._buffer.turns);
+	}
 }
```

`extensions/copilot/src/extension/extension/vscode-node/services.ts` (modified, +4/-1)

```diff
@@ -272,7 +272,10 @@ export function registerServices(builder: IInstantiationServiceBuilder, extensio
 	const sessionStoreDbPath = extensionContext.globalStorageUri
 		? path.join(extensionContext.globalStorageUri.fsPath, 'session-store.db')
 		: path.join(os.tmpdir(), 'copilot-session-store.db');
-	const sessionStore = new SessionStore(sessionStoreDbPath);
+	// On remote workspaces the storage path is typically a network filesystem
+	// that does not honour the POSIX locking WAL mode requires, so use a more
+	// robust rollback-journal configuration there.
+	const sessionStore = new SessionStore(sessionStoreDbPath, { remote: !!env.remoteName });
 	builder.define(ISessionStore, sessionStore);
 
 	// OTel SQLite store — created lazily, DB file only appears when dbSpanExporter.enabled is true
```

`extensions/copilot/src/platform/chronicle/common/sessionStore.ts` (modified, +13/-0)

```diff
@@ -9,6 +9,19 @@ import { createServiceIdentifier } from '../../../util/common/services';
 
 export const ISessionStore = createServiceIdentifier<ISessionStore>('ISessionStore');
 
+/**
+ * Options controlling how the {@link ISessionStore} backing database is opened.
+ */
+export interface SessionStoreOptions {
+	/**
+	 * Whether the database file lives on a remote/network filesystem (e.g. an
+	 * SSH-Remote workspace). When set, the store avoids WAL mode and uses a
+	 * rollback journal with a longer busy timeout, since network filesystems do
+	 * not provide the POSIX locking guarantees WAL relies on.
+	 */
+	readonly remote?: boolean;
+}
+
 // ── Row types (same as copilot-agent-runtime SessionStore) ──────────────────────
 
 /**
```

`extensions/copilot/src/platform/chronicle/node/sessionStore.ts` (modified, +84/-6)

```diff
@@ -3,10 +3,10 @@
  *  Licensed under the MIT License. See License.txt in the project root for license information.
  *--------------------------------------------------------------------------------------------*/
 
-import { mkdirSync } from 'fs';
+import { mkdirSync, rmSync } from 'fs';
 import { DatabaseSync } from 'node:sqlite';
 import { dirname } from 'path';
-import type { CheckpointRow, FileRow, ISessionStore, RefRow, SearchResult, SessionRow, TurnRow } from '../common/sessionStore';
+import type { CheckpointRow, FileRow, ISessionStore, RefRow, SearchResult, SessionRow, SessionStoreOptions, TurnRow } from '../common/sessionStore';
 
 /**
  * SQLite authorizer action codes that are safe for read-only access.
@@ -37,6 +37,26 @@ const DENIED_FUNCTIONS = new Set(['load_extension']);
 /** Schema version — bump when altering tables so existing DBs get migrated. */
 const SCHEMA_VERSION = 3;
 
+/**
+ * Substrings (matched case-insensitively) that identify a corrupt or otherwise
+ * unusable database file. These typically appear on non-POSIX network
+ * filesystems (NFS/SMB/sshfs) used by SSH-Remote workspaces, where SQLite's
+ * locking protocol is not honoured and the file can become permanently
+ * malformed.
+ */
+const CORRUPTION_ERROR_MARKERS = [
+	'malformed',
+	'file is not a database',
+	'not a database',
+	'disk image',
+	'disk i/o error',
+];
+
+function errorMessageIncludes(err: unknown, markers: readonly string[]): boolean {
+	const message = (err instanceof Error ? err.message : String(err)).toLowerCase();
+	return markers.some(marker => message.includes(marker));
+}
+
 /**
  * Session store backed by SQLite + FTS5.
  *
@@ -48,9 +68,11 @@ export class SessionStore implements ISessionStore {
 	declare readonly _serviceBrand: undefined;
 	private db: DatabaseSync | null = null;
 	private readonly dbPath: string;
+	private readonly remote: boolean;
 
-	constructor(dbPath: string) {
+	constructor(dbPath: string, options?: SessionStoreOptions) {
 		this.dbPath = dbPath;
+		this.remote = options?.remote ?? false;
 	}
 
 	/**
@@ -62,20 +84,51 @@ export class SessionStore implements ISessionStore {
 
 	/**
 	 * Lazily open (or create) the database and ensure the schema exists.
+	 *
+	 * On remote workspaces the database often lives on a network filesystem
+	 * (NFS/SMB/sshfs) that does not provide the POSIX locking guarantees WAL
+	 * mode relies on. If the file is detected to be corrupt it is deleted and
+	 * recreated once before giving up.
 	 */
 	private ensureDb(): DatabaseSync {
 		if (this.db) {
 			return this.db;
 		}
 
+		try {
+			return this.openDb();
+		} catch (err) {
+			// A corrupt on-disk database is unrecoverable in place. Delete it and
+			// the WAL/SHM sidecar files, then try once more with a fresh file.
+			if (this.dbPath !== ':memory:' && errorMessageIncludes(err, CORRUPTION_ERROR_MARKERS)) {
+				this.deleteDbFiles();
+				return this.openDb();
+			}
+			throw err;
+		}
+	}
+
+	/**
+	 * Open the database, configure pragmas and ensure the schema exists.
+	 */
+	private openDb(): DatabaseSync {
 		if (this.dbPath !== ':memory:') {
 			mkdirSync(dirname(this.dbPath), { recursive: true });
 		}
 
 		const db = new DatabaseSync(this.dbPath);
 		try {
-			db.exec('PRAGMA journal_mode = WAL');
-			db.exec('PRAGMA busy_timeout = 3000');
+			if (this.remote) {
+				// WAL requires shared-memory (-shm) plus POSIX byte-range locking,
+				// neither of which network filesystems reliably provide. A rollback
+				// journal with a longer busy timeout is far more robust there.
+				db.exec('PRAGMA journal_mode = DELETE');
+				db.exec('PRAGMA busy_timeout = 10000');
+				db.exec('PRAGMA synchronous = NORMAL');
+			} else {
+				db.exec('PRAGMA journal_mode = WAL');
+				db.exec('PRAGMA busy_timeout = 3000');
+			}
 			db.exec('PRAGMA foreign_keys = ON');
 			this.db = db;
 			this.ensureSchema();
@@ -87,6 +140,15 @@ export class SessionStore implements ISessionStore {
 		return this.db;
 	}
 
+	/**
+	 * Best-effort deletion of the database file and its WAL/SHM sidecar files.
+	 */
+	private deleteDbFiles(): void {
+		for (const suffix of ['', '-wal', '-shm', '-journal']) {
+			rmSync(this.dbPath + suffix, { force: true });
+		}
+	}
+
 	/**
 	 * Create or migrate tables to the current schema version.
 	 *
@@ -537,6 +599,10 @@ export class SessionStore implements ISessionStore {
 	 * Run a function inside a SQLite transaction (BEGIN/COMMIT/ROLLBACK).
 	 * All writes are batched into a single atomic commit, which is significantly
 	 * faster than auto-committing each individual INSERT.
+	 *
+	 * Transient lock contention is handled by SQLite's `busy_timeout` pragma; a
+	 * failed transaction propagates to the caller, which re-queues the writes for
+	 * the next flush rather than blocking here.
 	 */
 	runInTransaction(fn: () => void): void {
 		const db = this.ensureDb();
@@ -545,11 +611,23 @@ export class SessionStore implements ISessionStore {
 			fn();
 			db.exec('COMMIT');
 		} catch (err) {
-			db.exec('ROLLBACK');
+			this.rollbackQuietly(db);
 			throw err;
 		}
 	}
 
+	/**
+	 * Roll back the active transaction, swallowing the "no transaction is active"
+	 * error that occurs when the failure happened before BEGIN took effect.
+	 */
+	private rollbackQuietly(db: DatabaseSync): void {
+		try {
+			db.exec('ROLLBACK');
+		} catch {
+			// No active transaction to roll back — safe to ignore.
+		}
+	}
+
 	/**
 	 * Close the database connection.
 	 */
```

`extensions/copilot/src/platform/chronicle/node/test/sessionStore.spec.ts` (modified, +79/-0)

```diff
@@ -3,6 +3,9 @@
  *  Licensed under the MIT License. See License.txt in the project root for license information.
  *--------------------------------------------------------------------------------------------*/
 
+import { existsSync, mkdtempSync, rmSync, writeFileSync } from 'fs';
+import { tmpdir } from 'os';
+import { join } from 'path';
 import { afterEach, beforeEach, describe, expect, it } from 'vitest';
 import { SessionStore } from '../sessionStore';
 
@@ -235,3 +238,79 @@ describe('SessionStore', () => {
 		expect(store.getPath()).toBe(':memory:');
 	});
 });
+
+describe('SessionStore (on-disk resilience)', () => {
+	let dir: string;
+	let dbPath: string;
+	let store: SessionStore | undefined;
+
+	beforeEach(() => {
+		dir = mkdtempSync(join(tmpdir(), 'session-store-test-'));
+		dbPath = join(dir, 'session-store.db');
+	});
+
+	afterEach(() => {
+		store?.close();
+		store = undefined;
+		rmSync(dir, { recursive: true, force: true });
+	});
+
+	it('remote mode uses a rollback journal instead of WAL', () => {
+		store = new SessionStore(dbPath, { remote: true });
+		store.upsertSession({ id: 'session-1' });
+
+		// A rollback journal never creates the WAL shared-memory sidecar file.
+		expect(existsSync(dbPath + '-wal')).toBe(false);
+	});
+
+	it('local mode uses WAL', () => {
+		store = new SessionStore(dbPath);
+		store.upsertSession({ id: 'session-1' });
+
+		// WAL mode creates the -wal sidecar file once a write has occurred.
+		expect(existsSync(dbPath + '-wal')).toBe(true);
+	});
+
+	it('recreates a corrupt database file on open', () => {
+		// Simulate a malformed database (e.g. corruption on a network filesystem).
+		writeFileSync(dbPath, 'this is not a sqlite database');
+
+		store = new SessionStore(dbPath);
+		store.upsertSession({ id: 'session-1', branch: 'main' });
+
+		const session = store.getSession('session-1');
+		expect(session).toBeDefined();
+		expect(session!.id).toBe('session-1');
+	});
+
+	it('persists writes across reopen', () => {
+		store = new SessionStore(dbPath);
+		store.upsertSession({ id: 'session-1', branch: 'main' });
+		store.close();
+
+		store = new SessionStore(dbPath);
+		expect(store.getSession('session-1')!.branch).toBe('main');
+	});
+
+	it('runInTransaction commits all writes atomically', () => {
+		store = new SessionStore(dbPath);
+		store.runInTransaction(() => {
+			store!.upsertSession({ id: 'session-1' });
+			store!.insertTurn({ session_id: 'session-1', turn_index: 0, user_message: 'hi' });
+		});
+
+		expect(store.getStats().sessions).toBe(1);
+		expect(store.getTurns('session-1')).toHaveLength(1);
+	});
+
+	it('runInTransaction rolls back on error', () => {
+		store = new SessionStore(dbPath);
+		expect(() => store!.runInTransaction(() => {
+			store!.upsertSession({ id: 'session-1' });
+			throw new Error('boom');
+		})).toThrow('boom');
+
+		expect(store.getStats().sessions).toBe(0);
+	});
+});
+
```

### Issue A

```text
Chronicle: SQLite store is unreliable on SSH-Remote workspaces

## Problem

The chronicle local store uses SQLite for persistence. On SSH-Remote workspaces (Linux), SQLite encounters cascading failures due to network filesystems not providing the POSIX locking guarantees that SQLite requires.

The failure pattern is:
1. Initial locking protocol errors or disk I/O errors
2. Escalates to `database disk image is malformed`
3. Then `file is not a database` (corruption is now permanent)
4. All subsequent flush operations fail until the database file is deleted

This disproportionately affects heavy users in remote development scenarios — exactly the cohort most reliant on session history.

## Observed error categories (flush operation)

- `database disk image is malformed` — persistent corruption
- `file is not a database` — corruption past recovery
- `locking protocol` — concurrent access on non-POSIX FS
- `cannot rollback - no transaction is active` — state desync
- `database is locked` — contention

## Suggested mitigations

1. **Detect remote filesystem** and switch to WAL mode or a non-SQLite fallback (e.g., append-only JSON log) for workspaces where POSIX locking is not guaranteed
2. **Auto-recover from corruption** — detect malformed DB at init and recreate (with optional backup of raw data)
3. **Add retry with backoff** for transient locking errors before failing the flush

## Environment

Primarily affects: Linux + SSH-Remote (vscode-server)
Also observed in smaller numbers: Linux + tunnel connections
```

---

## P18

### Issue B

```text
The generated VS Code ADML policy files are not valid XML

- VS Code Version: 1.125.1
- OS Version: Windows / Group Policy ADMX/ADML

1. Download or generate the VS Code policy templates containing `VSCode.admx` and localized `VSCode.adml` files.
2. Validate the ADML files as XML, or try to load/import them through Windows Group Policy tooling.
3. XML parsing fails for the localized ADML files.

The following files are not valid XML:

- `en-us/VSCode.adml`
- `de-de/VSCode.adml`

The parser fails around the policy description strings for chat plugins.

Examples:

```xml
Plugin enablement. Keys are plugin IDs in `@` form; values enable or disable the plugin.
```

### Fix (pull request)

**policy: escape XML special characters in ADML/profile output**

```text
## Summary

Fixes #[ref] — Enterprise policy ADML files contained invalid XML because policy descriptions with angle brackets (e.g. `<plugin>@<marketplace>`, `<url>`) were inserted unescaped into XML text content. This caused upload failures in Microsoft Intune and Active Directory.
```

`build/lib/policies/policyData.jsonc` (modified, +2/-2)

```diff
@@ -61,7 +61,7 @@
             "localization": {
                 "description": {
                     "key": "chat.plugins.extraMarketplaces.policy",
-                    "value": "Additional plugin marketplaces to query. Keys are marketplace names; values are GitHub shorthand (`owner/repo[#ref]`) or Git URIs (`<url>[#ref]`)."
+                    "value": "Additional plugin marketplaces to query. Keys are marketplace names; values are GitHub shorthand (`owner/repo[#ref]`) or Git URIs (`{url}[#ref]`)."
                 }
             },
             "type": "object",
@@ -275,7 +275,7 @@
             "localization": {
                 "description": {
                     "key": "chat.plugins.enabledPlugins.policy",
-                    "value": "Plugin enablement. Keys are plugin IDs in `<plugin>@<marketplace>` form; values enable or disable the plugin."
+                    "value": "Plugin enablement. Keys are plugin IDs in `{plugin}@{marketplace}` form; values enable or disable the plugin."
                 }
             },
             "type": "object",
```

`build/lib/policies/render.ts` (modified, +9/-2)

```diff
@@ -5,6 +5,13 @@
 
 import type { NlsString, LanguageTranslations, Category, Policy, Translations, ProductJson } from './types.ts';
 
+export function escapeXml(value: string): string {
+	return value
+		.replace(/&/g, '&amp;')
+		.replace(/</g, '&lt;')
+		.replace(/>/g, '&gt;');
+}
+
 export function renderADMLString(prefix: string, moduleName: string, nlsString: NlsString, translations?: LanguageTranslations): string {
 	let value: string | undefined;
 
@@ -20,7 +27,7 @@ export function renderADMLString(prefix: string, moduleName: string, nlsString:
 		value = nlsString.value;
 	}
 
-	return `<string id="${prefix}_${nlsString.nlsKey.replace(/\./g, '_')}">${value}</string>`;
+	return `<string id="${prefix}_${nlsString.nlsKey.replace(/\./g, '_')}">${escapeXml(value)}</string>`;
 }
 
 export function renderProfileString(_prefix: string, moduleName: string, nlsString: NlsString, translations?: LanguageTranslations): string {
@@ -38,7 +45,7 @@ export function renderProfileString(_prefix: string, moduleName: string, nlsStri
 		value = nlsString.value;
 	}
 
-	return value;
+	return escapeXml(value);
 }
 
 export function renderADMX(regKey: string, versions: string[], categories: Category[], policies: Policy[]) {
```

`build/lib/test/policyConversion.test.ts` (modified, +48/-0)

```diff
@@ -534,4 +534,52 @@ suite('Policy E2E conversion', () => {
 		assert.ok(ObjectPolicy.from(category, policy), 'A union array|null type should be classified as an object policy');
 	});
 
+	test('descriptions containing angle brackets are escaped in ADML output (#[ref])', () => {
+		const policyData: ExportedPolicyDataDto = {
+			categories: [{ key: 'InteractiveSession', name: { key: 'interactiveSessionConfigurationTitle', value: 'Chat' } }],
+			policies: [
+				{
+					key: 'chat.plugins.enabledPlugins',
+					name: 'ChatEnabledPlugins',
+					category: 'InteractiveSession',
+					minimumVersion: '1.122',
+					localization: {
+						description: {
+							key: 'chat.plugins.enabledPlugins.policy',
+							value: 'Plugin enablement. Keys are plugin IDs in `<plugin>@<marketplace>` form; values enable or disable the plugin.'
+						}
+					},
+					type: 'object',
+					default: {},
+				},
+				{
+					key: 'chat.plugins.extraMarketplaces',
+					name: 'ChatExtraMarketplaces',
+					category: 'InteractiveSession',
+					minimumVersion: '1.122',
+					localization: {
+						description: {
+							key: 'chat.plugins.extraMarketplaces.policy',
+							value: 'Additional plugin marketplaces to query. Keys are marketplace names; values are GitHub shorthand (`owner/repo[#ref]`) or Git URIs (`<url>[#ref]`).'
+						}
+					},
+					type: 'object',
+					default: {},
+				}
+			]
+		};
+
+		const parsed = parsePolicies(policyData);
+		const { adml } = renderGP(mockProduct, parsed, []);
+		const enUs = adml.find(a => a.languageId === 'en-us');
+		assert.ok(enUs, 'en-us ADML should exist');
+
+		// Angle brackets must be escaped so the output is valid XML
+		assert.ok(enUs.contents.includes('&lt;plugin&gt;@&lt;marketplace&gt;'), 'angle brackets in descriptions must be XML-escaped');
+		assert.ok(enUs.contents.includes('&lt;url&gt;'), 'angle brackets in descriptions must be XML-escaped');
+		assert.ok(!enUs.contents.includes('<plugin>'), 'raw angle brackets must not appear in ADML output');
+		assert.ok(!enUs.contents.includes('<url>'), 'raw angle brackets must not appear in ADML output');
+	});
+
+
 });
```

`build/lib/test/render.test.ts` (modified, +59/-1)

```diff
@@ -5,13 +5,60 @@
 
 import assert from 'assert';
 import { suite, test } from 'node:test';
-import { renderADMLString, renderProfileString, renderADMX, renderADML, renderProfileManifest, renderMacOSPolicy, renderGP, renderJsonPolicies } from '../policies/render.ts';
+import { escapeXml, renderADMLString, renderProfileString, renderADMX, renderADML, renderProfileManifest, renderMacOSPolicy, renderGP, renderJsonPolicies } from '../policies/render.ts';
 import { type NlsString, type LanguageTranslations, type Category, type Policy, PolicyType } from '../policies/types.ts';
 
 suite('Render Functions', () => {
 
+	suite('escapeXml', () => {
+
+		test('should escape ampersands', () => {
+			assert.strictEqual(escapeXml('foo & bar'), 'foo &amp; bar');
+		});
+
+		test('should escape angle brackets', () => {
+			assert.strictEqual(escapeXml('<plugin>@<marketplace>'), '&lt;plugin&gt;@&lt;marketplace&gt;');
+		});
+
+		test('should escape all special characters together', () => {
+			assert.strictEqual(escapeXml('a < b & b > c'), 'a &lt; b &amp; b &gt; c');
+		});
+
+		test('should not alter strings without special characters', () => {
+			assert.strictEqual(escapeXml('plain text'), 'plain text');
+		});
+	});
+
 	suite('renderADMLString', () => {
 
+		test('should escape XML special characters in values', () => {
+			const nlsString: NlsString = {
+				value: 'Keys are plugin IDs in `<plugin>@<marketplace>` form',
+				nlsKey: 'test.description'
+			};
+
+			const result = renderADMLString('TestPrefix', 'testModule', nlsString);
+
+			assert.strictEqual(result, '<string id="TestPrefix_test_description">Keys are plugin IDs in `&lt;plugin&gt;@&lt;marketplace&gt;` form</string>');
+		});
+
+		test('should escape XML special characters in translated values', () => {
+			const nlsString: NlsString = {
+				value: 'Original',
+				nlsKey: 'test.key'
+			};
+
+			const translations: LanguageTranslations = {
+				'testModule': {
+					'test.key': 'Git URIs (`<url>[#ref]`)'
+				}
+			};
+
+			const result = renderADMLString('TestPrefix', 'testModule', nlsString, translations);
+
+			assert.strictEqual(result, '<string id="TestPrefix_test_key">Git URIs (`&lt;url&gt;[#ref]`)</string>');
+		});
+
 		test('should render ADML string without translations', () => {
 			const nlsString: NlsString = {
 				value: 'Test description',
@@ -115,6 +162,17 @@ suite('Render Functions', () => {
 
 			assert.strictEqual(result, 'Original profile value');
 		});
+
+		test('should escape XML special characters in values', () => {
+			const nlsString: NlsString = {
+				value: 'Git URIs (`<url>[#ref]`)',
+				nlsKey: 'profile.key'
+			};
+
+			const result = renderProfileString('ProfilePrefix', 'testModule', nlsString);
+
+			assert.strictEqual(result, 'Git URIs (`&lt;url&gt;[#ref]`)');
+		});
 	});
 
 	suite('renderADMX', () => {
```

`src/vs/workbench/contrib/chat/browser/chat.shared.contribution.ts` (modified, +2/-2)

```diff
@@ -1000,7 +1000,7 @@ configurationRegistry.registerConfiguration({
 				localization: {
 					description: {
 						key: 'chat.plugins.enabledPlugins.policy',
-						value: nls.localize('chat.plugins.enabledPlugins.policy', "Plugin enablement. Keys are plugin IDs in `<plugin>@<marketplace>` form; values enable or disable the plugin."),
+						value: nls.localize('chat.plugins.enabledPlugins.policy', "Plugin enablement. Keys are plugin IDs in `{plugin}@{marketplace}` form; values enable or disable the plugin."),
 					}
 				},
 			},
@@ -1045,7 +1045,7 @@ configurationRegistry.registerConfiguration({
 				localization: {
 					description: {
 						key: 'chat.plugins.extraMarketplaces.policy',
-						value: nls.localize('chat.plugins.extraMarketplaces.policy', "Additional plugin marketplaces to query. Keys are marketplace names; values are GitHub shorthand (`owner/repo[#ref]`) or Git URIs (`<url>[#ref]`)."),
+						value: nls.localize('chat.plugins.extraMarketplaces.policy', "Additional plugin marketplaces to query. Keys are marketplace names; values are GitHub shorthand (`owner/repo[#ref]`) or Git URIs (`{url}[#ref]`)."),
 					}
 				},
 			},
```

### Issue A

```text
Enterprise Policy language file invalid (.adml)

- VS Code Version: VSCode-win32-x64-1.123.0
- OS Version: Not applicable

## Steps to Reproduce:

1. Download ZIP based installer
2. Sign-in into Microsoft Intune and try uploading the `VSCode.admx` and `en-us\VSCode.adml` files
3. Receive error message

## Solution per GitHub Copilot:

I’m checking the ADML structure against the matching ADMX and the XML rules that Intune enforces, so I can identify the exact validation point rather than guess.

I’m locating the owning ADMX references for this language file and checking for any schema mismatch or missing resource IDs, which is the cheapest way to falsify whether the issue is just “bad XML” versus a real ADMX/ADML contract break.

Search complete: Inspect ADMX linkage

Searched codebase for "VSCode.admx VSCode.adml policy schema mismatches Intune validation", no results

Searched codebase for "ADMX ADML string and presentation ID references missing or mismatched", no results

Searched for files matching `**/VSCode.admx`, 1 match

Searched for files matching `**/VSCode.adml`, 14 matches

Searched for regex `VSCode.admx|VSCode.adml`, no results

Searched for regex `en-us|en_US|PresentationId|StringId` (`**/*.admx`), no results

Searched for regex `Category|PolicyDefinition|Policy|Resource` (`**/*.admx`), 133 results

Searched for regex ``, ``, and `` are parsed as child elements, not literal text. That makes the document malformed unless they are escaped as `&lt;plugin&gt;`, `&lt;marketplace&gt;`, and `&lt;url&gt;`. Intune validates the ADML as XML first, so it will reject the file before it even checks whether the ADMX/ADML references line up.

The fix is to escape those angle brackets in every affected ADML locale. For the English file, the two values should read roughly like this:

I did not see a matching ADMX/ADML ID mismatch in the portion I checked; the parser error is the strong root-cause candidate here. If you want, I can patch all affected ADML files in this policy set.

## Results

After manually patching the `.adml` file I was able to upload it into Intune.
```

---

## P19

### Issue B

```text
Copilot Chat - Embedded terminal output view flashes during command execution

Description:
When a command is running in the embedded terminal output view (shown in the Copilot Chat panel), the view flashes/flickers continuously every time the output updates.

1. Open Copilot Chat in VS Code
2. Ask Copilot to run a command that produces incremental output (e.g., dotnet build)
3. Observe the embedded terminal output view while the command runs

Expected Behavior:
The terminal output should update smoothly without visual flashing.

Actual Behavior:
The embedded terminal output view flashes/flickers repeatedly and quickly. It appears to flicker when the output is updated.

Affected Commands:

dotnet build (confirmed)
Possibly other commands with streaming output
```

### Fix (pull request)

**Fix chat terminal flicker during streaming**

```text
The embedded terminal in chat flickers to blank during command execution. I used `npm run test-node` to reproduce/test. I think the issue is in `chatTerminalCommandMirror.ts` when it can't append incrementally it calls `xterm.reset()` then `xterm.write(text)` as two separate calls and xterm renders a blank frame in between.

I changed it to do `write('\x1bc' + text)` instead which puts the reset and the new content in the same write call so xterm handles it all before painting. `\x1bc` is the same thing as `reset()` according to the xterm.js docs (`Perform a full reset (RIS, aka '\x1bc')`). I saw `terminalProcessManager.ts` already does this for seamless relaunch so it seemed like a valid approach.

Tested on Windows and seems to not flicker now.

Tries to fix #[ref] and #[ref]
```

`src/vs/workbench/contrib/terminal/browser/chatTerminalCommandMirror.ts` (modified, +8/-12)

```diff
@@ -308,12 +308,10 @@ export class DetachedTerminalCommandMirror extends Disposable implements IDetach
 			// if we blindly append.
 			const canAppend = !!this._lastVT && vt.text.length >= this._lastVT.length && this._vtBoundaryMatches(vt.text, this._lastVT.length);
 			if (!canAppend) {
-				// Reset the terminal if we had previous content (can't append, need full rewrite)
-				if (this._lastVT) {
-					detached.xterm.reset();
-				}
-				if (vt.text) {
-					detached.xterm.write(vt.text, resolve);
+				// Use \x1bc (RIS) + new content in one write to avoid a blank frame
+				const payload = this._lastVT ? `\x1bc${vt.text}` : vt.text;
+				if (payload) {
+					detached.xterm.write(payload, resolve);
 				} else {
 					resolve();
 				}
@@ -542,12 +540,10 @@ export class DetachedTerminalCommandMirror extends Disposable implements IDetach
 		const canAppend = !!this._lastVT && startLine >= previousCursor && vt.text.length >= this._lastVT.length && this._vtBoundaryMatches(vt.text, this._lastVT.length);
 		await new Promise<void>(resolve => {
 			if (!canAppend) {
-				// Reset the terminal if we had previous content (can't append, need full rewrite)
-				if (this._lastVT) {
-					detachedRaw.reset();
-				}
-				if (vt.text) {
-					detachedRaw.write(vt.text, resolve);
+				// Use \x1bc (RIS) + new content in one write to avoid a blank frame
+				const payload = this._lastVT ? `\x1bc${vt.text}` : vt.text;
+				if (payload) {
+					detachedRaw.write(payload, resolve);
 				} else {
 					resolve();
 				}
```

`src/vs/workbench/contrib/terminal/test/browser/chatTerminalCommandMirror.test.ts` (modified, +2/-4)

```diff
@@ -261,10 +261,8 @@ suite('Workbench - ChatTerminalCommandMirror', () => {
 			// Boundary should NOT match because the prefix diverged
 			strictEqual(boundaryMatches, false, 'Boundary check should detect divergence');
 
-			// When boundary doesn't match, the fix does a full reset + rewrite
-			// instead of corrupting the output by blind slicing
-			mirror.raw.reset();
-			await write(mirror, vt2);
+			// Use \x1bc (RIS) + new content in one write to avoid a blank frame
+			await write(mirror, `\x1bc${vt2}`);
 
 			// Final content should be the complete new VT, not corrupted
 			strictEqual(getBufferText(mirror), 'DifferentPrefixLine3');
```

### Issue A

```text
Chat inline terminal flickers a lot

Repro is running xterm.js integration tests:
```

---

## P20

### Issue B

```text
Agent Host: `Compact Conversation` in Context Window widget is a noop

Clicking the button does nothing
```

### Fix (pull request)

**feat: enhance chat context usage details with reactive rendering and equality checks**

```text
<!-- Thank you for submitting a Pull Request. Please:
* Read our Pull Request guidelines:
  https://github.com/microsoft/vscode/wiki/How-to-Contribute#pull-requests
* Associate an issue with the Pull Request.
* Ensure that the code is up-to-date with the `main` branch.
* Include a description of the proposed changes and how to test them.
-->
Fixes #[ref]
```

`src/vs/workbench/contrib/chat/browser/widgetHosts/viewPane/chatContextUsageDetails.ts` (modified, +11/-1)

```diff
@@ -7,6 +7,7 @@ import './media/chatContextUsageDetails.css';
 import * as dom from '../../../../../../base/browser/dom.js';
 import { toAction, type IAction } from '../../../../../../base/common/actions.js';
 import { Disposable } from '../../../../../../base/common/lifecycle.js';
+import { autorun, type IObservable } from '../../../../../../base/common/observable.js';
 import { localize } from '../../../../../../nls.js';
 import { IMenuService, MenuId } from '../../../../../../platform/actions/common/actions.js';
 import { IInstantiationService } from '../../../../../../platform/instantiation/common/instantiation.js';
@@ -58,6 +59,7 @@ export class ChatContextUsageDetails extends Disposable {
 
 	constructor(
 		private _chatWidget: IChatWidget | undefined,
+		private readonly _dataObservable: IObservable<IChatContextUsageData | undefined>,
 		@IInstantiationService private readonly instantiationService: IInstantiationService,
 		@IMenuService private readonly menuService: IMenuService,
 		@IContextKeyService private readonly contextKeyService: IContextKeyService,
@@ -128,6 +130,14 @@ export class ChatContextUsageDetails extends Disposable {
 		};
 		this._register(menu.onDidChange(updateActions));
 		updateActions();
+
+		this._register(autorun(reader => {
+			const data = this._dataObservable.read(reader);
+			// Re-render when the usage data changes; keep the last-rendered DOM when data becomes undefined.
+			if (data) {
+				this._render(data);
+			}
+		}));
 	}
 
 	setChatWidget(widget: IChatWidget): void {
@@ -152,7 +162,7 @@ export class ChatContextUsageDetails extends Disposable {
 		});
 	}
 
-	update(data: IChatContextUsageData): void {
+	private _render(data: IChatContextUsageData): void {
 		const { percentage, usedTokens, totalContextWindow, outputBufferPercentage, promptTokenDetails, sessionCost } = data;
 
 		// Update session cost — hide section when no cost data is available
```

`src/vs/workbench/contrib/chat/browser/widgetHosts/viewPane/chatContextUsageWidget.ts` (modified, +33/-10)

```diff
@@ -10,7 +10,8 @@ import { IDelayedHoverOptions } from '../../../../../../base/browser/ui/hover/ho
 import { IStringDictionary } from '../../../../../../base/common/collections.js';
 import { Emitter, Event } from '../../../../../../base/common/event.js';
 import { Disposable, DisposableStore, MutableDisposable } from '../../../../../../base/common/lifecycle.js';
-import { IObservable, observableValue } from '../../../../../../base/common/observable.js';
+import { IObservable, observableValue, observableValueOpts } from '../../../../../../base/common/observable.js';
+import { equals } from '../../../../../../base/common/arrays.js';
 import { localize } from '../../../../../../nls.js';
 import { IHoverService } from '../../../../../../platform/hover/browser/hover.js';
 import { IInstantiationService } from '../../../../../../platform/instantiation/common/instantiation.js';
@@ -56,6 +57,28 @@ export function resolveContextWindowInputTokens(
 		?? maxInputTokens;
 }
 
+/**
+ * Equality comparer for {@link IChatContextUsageData} used to suppress redundant updates.
+ *
+ * @internal - exported for testing
+ */
+export function isSameContextUsageData(a: IChatContextUsageData | undefined, b: IChatContextUsageData | undefined): boolean {
+	if (a === b) {
+		return true;
+	}
+	if (!a || !b) {
+		return false;
+	}
+	return a.usedTokens === b.usedTokens
+		&& a.completionTokens === b.completionTokens
+		&& a.totalContextWindow === b.totalContextWindow
+		&& a.percentage === b.percentage
+		&& a.outputBufferPercentage === b.outputBufferPercentage
+		&& a.sessionCost === b.sessionCost
+		&& equals(a.promptTokenDetails, b.promptTokenDetails, (x, y) =>
+			x.category === y.category && x.label === y.label && x.percentageOfPrompt === y.percentageOfPrompt);
+}
+
 /**
  * A reusable circular progress indicator that displays a ring.
  * The ring fills clockwise from the top based on the percentage value.
@@ -143,7 +166,7 @@ export class ChatContextUsageWidget extends Disposable {
 	private readonly _contextUsageDetails = this._register(new MutableDisposable<ChatContextUsageDetails>());
 	private _chatWidget: IChatWidget | undefined;
 
-	private currentData: IChatContextUsageData | undefined;
+	private readonly _currentData = observableValueOpts<IChatContextUsageData | undefined>({ owner: this, equalsFn: isSameContextUsageData }, undefined);
 
 	private static readonly _OPENED_STORAGE_KEY = 'chat.contextUsage.hasBeenOpened';
 	private static readonly _HOVER_ID = 'chat.contextUsage';
@@ -199,7 +222,7 @@ export class ChatContextUsageWidget extends Disposable {
 				this._enabled = this.configurationService.getValue<boolean>(ChatConfiguration.ChatContextUsageEnabled) !== false;
 				if (!this._enabled) {
 					this.hide();
-				} else if (this.currentData) {
+				} else if (this._currentData.get()) {
 					this.show();
 				}
 			}
@@ -239,13 +262,13 @@ export class ChatContextUsageWidget extends Disposable {
 	};
 
 	private _createDetails(): ChatContextUsageDetails | undefined {
-		if (!this._isVisible.get() || !this.currentData) {
+		if (!this._isVisible.get() || !this._currentData.get()) {
 			return undefined;
 		}
 		if (!this._contextUsageDetails.value) {
-			this._contextUsageDetails.value = this.instantiationService.createInstance(ChatContextUsageDetails, this._chatWidget);
+			// Details subscribes to `_currentData` and re-renders reactively.
+			this._contextUsageDetails.value = this.instantiationService.createInstance(ChatContextUsageDetails, this._chatWidget, this._currentData);
 		}
-		this._contextUsageDetails.value.update(this.currentData);
 		return this._contextUsageDetails.value;
 	}
 
@@ -294,14 +317,14 @@ export class ChatContextUsageWidget extends Disposable {
 
 		if (!lastRequest) {
 			// New/empty chat session clear everything
-			this.currentData = undefined;
+			this._currentData.set(undefined, undefined);
 			this.hide();
 			return;
 		}
 
 		if (!lastRequest.response || !lastRequest.modelId) {
 			// Pending request keep old data visible if available
-			if (!this.currentData) {
+			if (!this._currentData.get()) {
 				this.hide();
 			}
 			return;
@@ -399,7 +422,7 @@ export class ChatContextUsageWidget extends Disposable {
 		// context window of its own, so fall back to the model that actually served the request (see issue #[ref]).
 		const contextWindow = this.resolveContextWindow(this._selectedModelId) ?? this.resolveContextWindow(effectiveModelId);
 		if (!usage || !contextWindow) {
-			if (!this.currentData) {
+			if (!this._currentData.get()) {
 				this.hide();
 			}
 			return;
@@ -432,7 +455,7 @@ export class ChatContextUsageWidget extends Disposable {
 	}
 
 	private render(data: IChatContextUsageData): void {
-		this.currentData = data;
+		this._currentData.set(data, undefined);
 
 		// Pie chart shows actual usage percentage only
 		this.progressIndicator.setProgress(data.percentage);
```

`src/vs/workbench/contrib/chat/test/browser/widgetHosts/viewPane/chatContextUsageDetails.test.ts` (added, +49/-0)

```diff
@@ -0,0 +1,49 @@
+/*---------------------------------------------------------------------------------------------
+ *  Copyright (c) Microsoft Corporation. All rights reserved.
+ *  Licensed under the MIT License. See License.txt in the project root for license information.
+ *--------------------------------------------------------------------------------------------*/
+
+import assert from 'assert';
+import { ensureNoDisposablesAreLeakedInTestSuite } from '../../../../../../../base/test/common/utils.js';
+import { observableValue } from '../../../../../../../base/common/observable.js';
+import { workbenchInstantiationService } from '../../../../../../test/browser/workbenchTestServices.js';
+import { ChatContextUsageDetails, IChatContextUsageData } from '../../../../browser/widgetHosts/viewPane/chatContextUsageDetails.js';
+
+suite('ChatContextUsageDetails', () => {
+	const disposables = ensureNoDisposablesAreLeakedInTestSuite();
+
+	function data(overrides: Partial<IChatContextUsageData> = {}): IChatContextUsageData {
+		return {
+			usedTokens: 50_000,
+			completionTokens: 4_000,
+			totalContextWindow: 100_000,
+			percentage: 50,
+			...overrides,
+		};
+	}
+
+	function tokenText(details: ChatContextUsageDetails): string | null | undefined {
+		return details.domNode.querySelector('.quota-value')?.textContent;
+	}
+
+	function createDetails(initial: IChatContextUsageData | undefined) {
+		const instaService = workbenchInstantiationService(undefined, disposables);
+		const observable = observableValue<IChatContextUsageData | undefined>('test', initial);
+		const details = disposables.add(instaService.createInstance(ChatContextUsageDetails, undefined, observable));
+		return { details, observable };
+	}
+
+	test('renders the initial data on construction', () => {
+		const { details } = createDetails(data({ percentage: 42 }));
+		assert.strictEqual(tokenText(details), '42%');
+	});
+
+	test('re-renders in place when the observable changes (open-popover refresh)', () => {
+		const { details, observable } = createDetails(data({ percentage: 80 }));
+		assert.strictEqual(tokenText(details), '80%');
+
+		// Simulate a mid-session change (e.g. after /compact) while the popover instance stays alive.
+		observable.set(data({ percentage: 15 }), undefined);
+		assert.strictEqual(tokenText(details), '15%');
+	});
+});
```

`src/vs/workbench/contrib/chat/test/browser/widgetHosts/viewPane/chatContextUsageWidget.test.ts` (modified, +32/-1)

```diff
@@ -12,7 +12,8 @@ import { IHoverService } from '../../../../../../../platform/hover/browser/hover
 import { IInstantiationService } from '../../../../../../../platform/instantiation/common/instantiation.js';
 import { MockContextKeyService } from '../../../../../../../platform/keybinding/test/common/mockKeybindingService.js';
 import { InMemoryStorageService } from '../../../../../../../platform/storage/common/storage.js';
-import { ChatContextUsageWidget, resolveContextWindowInputTokens } from '../../../../browser/widgetHosts/viewPane/chatContextUsageWidget.js';
+import { ChatContextUsageWidget, isSameContextUsageData, resolveContextWindowInputTokens } from '../../../../browser/widgetHosts/viewPane/chatContextUsageWidget.js';
+import { IChatContextUsageData } from '../../../../browser/widgetHosts/viewPane/chatContextUsageDetails.js';
 import { IChatUsage } from '../../../../common/chatService/chatService.js';
 import { ILanguageModelChatMetadata, ILanguageModelConfigurationSchema, ILanguageModelsService } from '../../../../common/languageModels.js';
 import { IChatRequestModel, IChatResponseModel } from '../../../../common/model/chatModel.js';
@@ -83,6 +84,36 @@ suite('resolveContextWindowInputTokens', () => {
 	});
 });
 
+suite('isSameContextUsageData', () => {
+	ensureNoDisposablesAreLeakedInTestSuite();
+
+	const base: IChatContextUsageData = {
+		usedTokens: 50_000,
+		completionTokens: 4_000,
+		totalContextWindow: 100_000,
+		percentage: 50,
+		outputBufferPercentage: 8,
+		sessionCost: 2,
+		promptTokenDetails: [{ category: 'files', label: 'a', percentageOfPrompt: 40 }],
+	};
+
+	test('treats fresh objects with identical fields as equal (avoids redundant popover repaints)', () => {
+		assert.strictEqual(isSameContextUsageData(base, { ...base, promptTokenDetails: [{ ...base.promptTokenDetails![0] }] }), true);
+	});
+
+	test('detects changes in any displayed field, including the token-details breakdown', () => {
+		assert.strictEqual(isSameContextUsageData(base, { ...base, percentage: 15 }), false);
+		assert.strictEqual(isSameContextUsageData(base, { ...base, sessionCost: 3 }), false);
+		assert.strictEqual(isSameContextUsageData(base, { ...base, promptTokenDetails: [{ category: 'files', label: 'a', percentageOfPrompt: 41 }] }), false);
+	});
+
+	test('handles undefined on either side', () => {
+		assert.strictEqual(isSameContextUsageData(undefined, undefined), true);
+		assert.strictEqual(isSameContextUsageData(base, undefined), false);
+		assert.strictEqual(isSameContextUsageData(undefined, base), false);
+	});
+});
+
 suite('ChatContextUsageWidget', () => {
 	const store = ensureNoDisposablesAreLeakedInTestSuite();
```

### Issue A

```text
Compact conversation doesnt work in AH

The context widget has a "Compact Conversation" action that is inoperable in the AH sessions. Clicking on it doesn't do anything
```

---

## P21

### Issue B

```text
Session target picker omits agent icon for non-Copilot CLI agent host agents

- VS Code Version: 
- OS Version: 

1. Start a non-Copilot CLI agent host session (a session not provided by the Copilot CLI).
2. Open the Chat/Agent Sessions UI and open the session target picker.
3. Observe that the session target entry does not show the agent's icon next to the session — the code is hard-coded to not use the agent icon.

Relevant code: https://github.com/microsoft/vscode/blob/1bfe9b8baf8f1be30484b00b55bf77bc27a54524/src/vs/workbench/contrib/chat/browser/agentSessions/agentSessions.ts#L89-L90 (the value for Copilot CLI is hard coded there)

Expected behavior:
- The session target picker should show the agent's icon for non-Copilot CLI agent host agents so users can visually identify the agent quickly.

Actual behavior:
- The session target picker does not show the agent icon for these sessions due to hard-coded behavior.

[View original Slack conversation](https://vscodeteam.slack.com/archives/C0AKR94N3CK/p1781372787314289?thread_ts=1781372787.314289&cid=C0AKR94N3CK)
```

### Fix (pull request)

**feat: add new agent session providers for Claude and Codex**

```text
<!-- Thank you for submitting a Pull Request. Please:
* Read our Pull Request guidelines:
  https://github.com/microsoft/vscode/wiki/How-to-Contribute#pull-requests
* Associate an issue with the Pull Request.
* Ensure that the code is up-to-date with the `main` branch.
* Include a description of the proposed changes and how to test them.
-->
Fixes #[ref]
```

`src/vs/workbench/contrib/chat/browser/agentSessions/agentSessions.ts` (modified, +13/-0)

```diff
@@ -19,6 +19,8 @@ export enum AgentSessionProviders {
 	Codex = SessionType.Codex,
 	Growth = SessionType.Growth,
 	AgentHostCopilot = SessionType.AgentHostCopilot,
+	AgentHostClaude = SessionType.AgentHostClaude,
+	AgentHostCodex = SessionType.AgentHostCodex,
 }
 
 /**
@@ -45,6 +47,8 @@ export function getAgentSessionProvider(sessionResource: URI | string): AgentSes
 		case AgentSessionProviders.Claude:
 		case AgentSessionProviders.Codex:
 		case AgentSessionProviders.AgentHostCopilot:
+		case AgentSessionProviders.AgentHostClaude:
+		case AgentSessionProviders.AgentHostCodex:
 			return type;
 		default:
 			return undefined;
@@ -60,8 +64,10 @@ export function getAgentSessionProviderName(provider: AgentSessionTarget): strin
 		case AgentSessionProviders.Cloud:
 			return localize('chat.session.providerLabel.cloud', "Cloud");
 		case AgentSessionProviders.Claude:
+		case AgentSessionProviders.AgentHostClaude:
 			return 'Claude';
 		case AgentSessionProviders.Codex:
+		case AgentSessionProviders.AgentHostCodex:
 			return 'Codex';
 		case AgentSessionProviders.Growth:
 			return 'Growth';
@@ -81,8 +87,10 @@ export function getAgentSessionProviderIcon(provider: AgentSessionTarget): Theme
 		case AgentSessionProviders.Cloud:
 			return Codicon.cloud;
 		case AgentSessionProviders.Codex:
+		case AgentSessionProviders.AgentHostCodex:
 			return Codicon.openai;
 		case AgentSessionProviders.Claude:
+		case AgentSessionProviders.AgentHostClaude:
 			return Codicon.claude;
 		case AgentSessionProviders.Growth:
 			return Codicon.lightbulb;
@@ -101,7 +109,9 @@ export function isFirstPartyAgentSessionProvider(provider: AgentSessionTarget):
 		case AgentSessionProviders.AgentHostCopilot:
 			return true;
 		case AgentSessionProviders.Claude:
+		case AgentSessionProviders.AgentHostClaude:
 		case AgentSessionProviders.Codex:
+		case AgentSessionProviders.AgentHostCodex:
 		case AgentSessionProviders.Growth:
 			return false;
 		default:
@@ -125,6 +135,8 @@ export function getAgentCanContinueIn(provider: AgentSessionTarget): boolean {
 		case AgentSessionProviders.Codex:
 		case AgentSessionProviders.Growth:
 		case AgentSessionProviders.AgentHostCopilot:
+		case AgentSessionProviders.AgentHostClaude:
+		case AgentSessionProviders.AgentHostCodex:
 			return false;
 		default:
 			return false;
@@ -140,6 +152,7 @@ export function getAgentSessionProviderDescription(provider: AgentSessionTarget)
 		case AgentSessionProviders.Cloud:
 			return localize('chat.session.providerDescription.cloud', "Delegate tasks to the GitHub Copilot coding agent. The agent iterates via chat and works asynchronously in the cloud to implement changes and pull requests as needed.");
 		case AgentSessionProviders.Claude:
+		case AgentSessionProviders.AgentHostClaude:
 			return localize('chat.session.providerDescription.claude', "Delegate tasks to the Claude Agent SDK using the Claude models included in your GitHub Copilot subscription. The agent iterates via chat and works interactively to implement changes on your main workspace.");
 		case AgentSessionProviders.Codex:
 			return localize('chat.session.providerDescription.codex', "Opens a new Codex session in the editor. Codex sessions can be managed from the chat sessions view.");
```

`src/vs/workbench/contrib/chat/common/chatSessionsService.ts` (modified, +2/-0)

```diff
@@ -302,6 +302,8 @@ export namespace SessionType {
 	export const Codex = 'openai-codex';
 	export const Growth = 'copilot-growth';
 	export const AgentHostCopilot = 'agent-host-copilotcli';
+	export const AgentHostClaude = 'agent-host-claude';
+	export const AgentHostCodex = 'agent-host-codex';
 }
 
 /**
```

`src/vs/workbench/contrib/chat/test/browser/agentSessions/agentSessionViewModel.test.ts` (modified, +31/-1)

```diff
@@ -22,7 +22,7 @@ import { MenuId } from '../../../../../../platform/actions/common/actions.js';
 import { ILifecycleService } from '../../../../../services/lifecycle/common/lifecycle.js';
 import { TestInstantiationService } from '../../../../../../platform/instantiation/test/common/instantiationServiceMock.js';
 import { IStorageService, StorageScope, StorageTarget } from '../../../../../../platform/storage/common/storage.js';
-import { AgentSessionProviders, getAgentCanContinueIn, getAgentSessionProviderIcon, getAgentSessionProviderName } from '../../../browser/agentSessions/agentSessions.js';
+import { AgentSessionProviders, getAgentCanContinueIn, getAgentSessionProvider, getAgentSessionProviderIcon, getAgentSessionProviderName } from '../../../browser/agentSessions/agentSessions.js';
 
 class StaticChatSessionItemController implements IChatSessionItemController {
 	readonly onDidChangeChatSessionItems = Event.None;
@@ -2184,6 +2184,36 @@ suite('AgentSessions', () => {
 			assert.strictEqual(icon.id, Codicon.lightbulb.id);
 		});
 
+		test('should return correct name for AgentHostClaude provider', () => {
+			const name = getAgentSessionProviderName(AgentSessionProviders.AgentHostClaude);
+			assert.strictEqual(name, 'Claude');
+		});
+
+		test('should return correct icon for AgentHostClaude provider', () => {
+			const icon = getAgentSessionProviderIcon(AgentSessionProviders.AgentHostClaude);
+			assert.strictEqual(icon.id, Codicon.claude.id);
+		});
+
+		test('should return correct name for AgentHostCodex provider', () => {
+			const name = getAgentSessionProviderName(AgentSessionProviders.AgentHostCodex);
+			assert.strictEqual(name, 'Codex');
+		});
+
+		test('should return correct icon for AgentHostCodex provider', () => {
+			const icon = getAgentSessionProviderIcon(AgentSessionProviders.AgentHostCodex);
+			assert.strictEqual(icon.id, Codicon.openai.id);
+		});
+
+		test('should resolve AgentHostClaude provider from session type', () => {
+			const provider = getAgentSessionProvider(AgentSessionProviders.AgentHostClaude);
+			assert.strictEqual(provider, AgentSessionProviders.AgentHostClaude);
+		});
+
+		test('should resolve AgentHostCodex provider from session type', () => {
+			const provider = getAgentSessionProvider(AgentSessionProviders.AgentHostCodex);
+			assert.strictEqual(provider, AgentSessionProviders.AgentHostCodex);
+		});
+
 		test('should handle Local provider type in model', async () => {
 			return runWithFakedTimers({}, async () => {
 				const instantiationService = disposables.add(workbenchInstantiationService(undefined, disposables));
```

### Issue A

```text
Sessions filter shows agent id instead of name for non-Copilot CLI agent host agents

- VS Code Version: 
- OS Version: 

1. Start a non-Copilot CLI agent host agent (a session not provided by the Copilot CLI).
2. Open the Chat Sessions UI in the editor window and look at the sessions filter in the editor window.
3. Observe `agent-host-claude` and `agent-host-codex` but also `Copilot CLI [Agent Host]`

Relevant code: https://github.com/microsoft/vscode/blob/1bfe9b8baf8f1be30484b00b55bf77bc27a54524/src/vs/workbench/contrib/chat/browser/agentSessions/agentSessions.ts#L68-L69 (the value is hard coded there)

Expected behavior:
- The sessions filter should display the agent's name (displayName) for non-Copilot CLI agent host agents so users can identify sessions easily.

Actual behavior:

[View original Slack conversation](https://vscodeteam.slack.com/archives/C0AKR94N3CK/p1781372787314289?thread_ts=1781372787.314289&cid=C0AKR94N3CK)
```

---

## P22

### Issue B

```text
Installed tools don't appear in the tools customization view

Testing #[ref]

- Open the tools cutsomization view
- Install tools from the marketplace
- Press the back button to view all the tools
- Note the installed tools are not visible

https://github.com/user-attachments/assets/8e6f2c1a-83c3-4deb-a313-0c2c8e9650a1
```

### Fix (pull request)

**chat: fix Plugins customizations tab stuck on marketplace (#[ref])**

```text
Fixes #[ref]

In the Customizations dialog, the Plugins tab could get stuck on the marketplace ("Browse Marketplace") view with no way to return to installed plugins, and installing via "Install Plugin from Source" gave no feedback in the dialog.

The Plugins widget was modeled on the MCP Servers widget but was missing two things the MCP widget already has: a **Back button** to leave browse mode, and a path to return to the installed view after an install.

## Changes

- **`pluginListWidget.ts`** — Add a **Back button** (mirroring `mcpListWidget.ts`) that is shown only in marketplace browse mode, so users can return to the installed plugins list. Previously browse mode merely hid the "Browse Marketplace" button with no replacement.
- **`pluginListWidget.ts` + `chatPluginActions.ts`** — The "Install Plugin from Source" add action now **awaits the install and exits browse mode on success**, so the newly installed plugin is revealed in the installed list (source-installed plugins may not appear in the marketplace). `InstallFromSourceAction.run` was refactored to await the full flow, return a `boolean` success, and accept a `skipReveal` option that suppresses the Extensions-viewlet redirect when invoked from the dialog.

The sidebar/overview counter is already driven reactively by `getPluginCount()` → `IAgentPluginService.plugins`, so it updates on its own once the widget returns to the installed view.

## Notes for reviewers

- Legacy callers (F1 command and the `InstalledAgentPlugins` view-title menu) are unchanged: `skipReveal` defaults off, and they ignore the new return value.
- `npm run typecheck-client` and `npm run valid-layers-check` both pass.

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>
```

`src/vs/workbench/contrib/chat/browser/actions/chatPluginActions.ts` (modified, +65/-45)

```diff
@@ -4,7 +4,7 @@
  *--------------------------------------------------------------------------------------------*/
 
 import { Codicon } from '../../../../../base/common/codicons.js';
-import { DisposableStore } from '../../../../../base/common/lifecycle.js';
+import { DisposableStore, toDisposable } from '../../../../../base/common/lifecycle.js';
 import { localize, localize2 } from '../../../../../nls.js';
 import { Action2, MenuId, registerAction2 } from '../../../../../platform/actions/common/actions.js';
 import { ICommandService } from '../../../../../platform/commands/common/commands.js';
@@ -45,6 +45,11 @@ export class ManagePluginsAction extends Action2 {
 	}
 }
 
+interface IInstallFromSourceActionOptions {
+	/** When `true`, do not reveal the installed plugin in the Extensions viewlet after install. */
+	readonly skipReveal?: boolean;
+}
+
 class InstallFromSourceAction extends Action2 {
 	static readonly ID = 'workbench.action.chat.installPluginFromSource';
 
@@ -69,7 +74,7 @@ class InstallFromSourceAction extends Action2 {
 		});
 	}
 
-	async run(accessor: ServicesAccessor): Promise<void> {
+	async run(accessor: ServicesAccessor, options?: IInstallFromSourceActionOptions): Promise<boolean> {
 		const quickInputService = accessor.get(IQuickInputService);
 		const pluginInstallService = accessor.get(IPluginInstallService);
 		const extensionsWorkbenchService = accessor.get(IExtensionsWorkbenchService);
@@ -85,56 +90,71 @@ class InstallFromSourceAction extends Action2 {
 			inputBox.validationMessage = undefined;
 		}));
 
-		let installing = false;
-		store.add(inputBox.onDidHide(() => {
-			if (!installing) {
-				store.dispose();
-			}
-		}));
+		return new Promise<boolean>(resolve => {
+			let installing = false;
+			let installed = false;
+			store.add(toDisposable(() => resolve(installed)));
 
-		store.add(inputBox.onDidAccept(async () => {
-			const source = inputBox.value.trim();
-			if (!source) {
-				return;
-			}
+			store.add(inputBox.onDidHide(() => {
+				if (!installing) {
+					store.dispose();
+				}
+			}));
 
-			// Quick format validation keeps the input box open for correction.
-			const validationError = pluginInstallService.validatePluginSource(source);
-			if (validationError) {
-				inputBox.validationMessage = validationError;
-				return;
-			}
+			store.add(inputBox.onDidAccept(async () => {
+				const source = inputBox.value.trim();
+				if (!source) {
+					return;
+				}
 
-			// Show busy state and prevent concurrent installs.
-			inputBox.busy = true;
-			inputBox.enabled = false;
-			installing = true;
-			try {
-				// Hide the input box so it doesn't conflict with trust/progress dialogs.
-				inputBox.hide();
-
-				const result = await pluginInstallService.installPluginFromValidatedSource(source);
-				if (!result.success) {
-					if (result.message) {
-						// Re-open with the error so the user can correct their input.
-						inputBox.validationMessage = result.message;
+				// Quick format validation keeps the input box open for correction.
+				const validationError = pluginInstallService.validatePluginSource(source);
+				if (validationError) {
+					inputBox.validationMessage = validationError;
+					return;
+				}
+
+				// Show busy state and prevent concurrent installs.
+				inputBox.busy = true;
+				inputBox.enabled = false;
+				installing = true;
+				try {
+					// Hide the input box so it doesn't conflict with trust/progress dialogs.
+					inputBox.hide();
+
+					const result = await pluginInstallService.installPluginFromValidatedSource(source);
+					if (!result.success) {
+						if (result.message) {
+							// Re-open with the error so the user can correct their input.
+							inputBox.validationMessage = result.message;
+						}
+						inputBox.show();
+					} else {
+						installed = true;
+						if (!options?.skipReveal) {
+							const ref = parseMarketplaceReference(source);
+							if (ref) {
+								extensionsWorkbenchService.openSearch(`@agentPlugins ${ref.displayLabel}`);
+							}
+						}
+						store.dispose();
 					}
+				} catch (e) {
+					// An unexpected failure (e.g. cancelled trust prompt) would otherwise
+					// leave the hidden input box and awaited promise stuck. Re-show it with
+					// the error so the user can retry or cancel.
+					const detail = e instanceof Error ? e.message : String(e);
+					inputBox.validationMessage = localize('installFromSourceFailed', "Failed to install plugin: {0}", detail);
 					inputBox.show();
-				} else {
-					const ref = parseMarketplaceReference(source);
-					if (ref) {
-						extensionsWorkbenchService.openSearch(`@agentPlugins ${ref.displayLabel}`);
+				} finally {
+					installing = false;
+					if (!store.isDisposed) {
+						inputBox.busy = false;
+						inputBox.enabled = true;
 					}
-					store.dispose();
 				}
-			} finally {
-				installing = false;
-				if (!store.isDisposed) {
-					inputBox.busy = false;
-					inputBox.enabled = true;
-				}
-			}
-		}));
+			}));
+		});
 	}
 }
```

`src/vs/workbench/contrib/chat/browser/aiCustomization/pluginListWidget.ts` (modified, +19/-1)

```diff
@@ -437,6 +437,7 @@ export class PluginListWidget extends Disposable {
 	private readonly disabledLinkListener = this._register(new MutableDisposable());
 	private buttonContainer!: HTMLElement;
 	private browseButton!: Button;
+	private backButton!: Button;
 	private addButtonContainer!: HTMLElement;
 	private addButtonSimple!: Button;
 	private addButton!: ButtonWithDropdown;
@@ -555,6 +556,15 @@ export class PluginListWidget extends Disposable {
 		// Button container (Browse Marketplace + Add actions + Create Plugin)
 		this.buttonContainer = DOM.append(this.searchAndButtonContainer, $('.list-button-group'));
 
+		// Back button (visible only in marketplace browse mode)
+		const backButtonContainer = DOM.append(this.buttonContainer, $('.list-add-button-container'));
+		const backToInstalledLabel = localize('backToInstalledPlugins', "Back to Installed Plugins");
+		this.backButton = this._register(new Button(backButtonContainer, { ...defaultButtonStyles, secondary: true, supportIcons: true, title: backToInstalledLabel, ariaLabel: backToInstalledLabel }));
+		this.backButton.label = `$(${Codicon.arrowLeft.id}) ${localize('pluginBrowseBack', "Back")}`;
+		this.backButton.element.classList.add('list-add-button');
+		backButtonContainer.style.display = 'none';
+		this._register(this.backButton.onDidClick(() => this.toggleBrowseMode(false)));
+
 		const browseButtonContainer = DOM.append(this.buttonContainer, $('.list-add-button-container'));
 		const browseMarketplaceLabel = localize('browseMarketplace', "Browse Marketplace");
 		this.browseButton = this._register(new Button(browseButtonContainer, { ...defaultButtonStyles, secondary: true, supportIcons: true, title: browseMarketplaceLabel, ariaLabel: browseMarketplaceLabel }));
@@ -843,7 +853,14 @@ export class PluginListWidget extends Disposable {
 				label: localize('installFromSource', "Install Plugin from Source"),
 				tooltip: localize('installFromSource', "Install Plugin from Source"),
 				icon: Codicon.add,
-				run: () => this.commandService.executeCommand('workbench.action.chat.installPluginFromSource'),
+				run: async () => {
+					const installed = await this.commandService.executeCommand<boolean>('workbench.action.chat.installPluginFromSource', { skipReveal: true });
+					// Return to the installed list so the newly installed plugin is
+					// visible — source-installed plugins may not appear in the marketplace.
+					if (installed && this.browseMode) {
+						this.exitBrowseMode();
+					}
+				},
 			},
 		];
 	}
@@ -893,6 +910,7 @@ export class PluginListWidget extends Disposable {
 		this.searchQuery = '';
 
 		this.browseButton.element.parentElement!.style.display = browse ? 'none' : '';
+		this.backButton.element.parentElement!.style.display = browse ? '' : 'none';
 
 		this.searchInput.setPlaceHolder(browse
 			? localize('searchMarketplacePlaceholder', "Search plugin marketplace...")
```

### Issue A

```text
Customizations dialog: plugins tab only shows martketplace plugins

- start without any plugins installed
 - got to the plugns tab on the customization diallog
 - click on 'Browse Marketplace`: this will show a list of plugins to install
 - now click 'Install Plugin from Source`, enter `https://github.com/microsoft/vscode-team-kit` and pick a plugin

:bug: 
- No information that the plugin has been installed
- The overview did not increase the counter: should show that 1 plugin is installed
- the plugin page still shows the marketplace plugins. I don't find a way to go back to the view of installed plugins
```

---

## P23

### Issue B

```text
[Remote SSH] Activity bar icons missing due to CORS blocking vscode-managed-remote-resource:// font scheme (1.123 regression)

1. Connect to a remote host via Remote SSH extension
2. Open VSCode with a remote workspace
3. Observe that activity bar icons from extensions (GitLens, Database Client, Claude Code, vscode-icons) are missing/invisible

**Expected:** Icons render normally in the activity bar
**Actual:** Icons are invisible (buttons still clickable but no icon shown)

**Root cause visible in Developer Tools console:**
Access to font at 'vscode-managed-remote-resource://...' from origin 'vscode-file://vscode-app' 
has been blocked by CORS policy: Cross origin requests are only supported for protocol schemes: 
chrome, chrome-extension, chrome-untrusted, data, http, https, vscode-file, vscode-remote-resource, vscode-webview.

The scheme `vscode-managed-remote-resource` is not in the allowlist, while `vscode-remote-resource` is.
This regression was introduced in 1.123.0 — downgrading to 1.122.1 resolves the issue.

**VSCode version:** 1.123.0
**OS:** Windows (client), Linux (remote)
**Remote SSH extension:** 0.124.0

Remote OS version: Linux x64 5.10.0-35-amd64
```

### Fix (pull request)

**fix: cors capability registration for vscode-managed-remote-resource scheme**

```text
Fixes #[ref]
```

`src/main.ts` (modified, +4/-0)

```diff
@@ -105,6 +105,10 @@ protocol.registerSchemesAsPrivileged([
 	{
 		scheme: 'vscode-remote-resource',
 		privileges: { secure: true, supportFetchAPI: true, corsEnabled: true }
+	},
+	{
+		scheme: 'vscode-managed-remote-resource',
+		privileges: { secure: true, supportFetchAPI: true, corsEnabled: true }
 	}
 ]);
```

### Issue A

```text
[Remote-SSH] Extension icons/fonts (SVG/WOFF2) blocked by CORS policy after recent update (vscode-managed-remote-resource)

### Bug Description
After updating to the latest version of VS Code, many extension icons and fonts (e.g., CMake Tools, Todo Tree, GitLens, Gerrit) are completely missing when working in a Remote-SSH workspace. 

Checking the Developer Tools console reveals that the underlying `vscode-managed-remote-resource://` protocol is being blocked by a strict CORS policy. This appears to be a regression bug related to webview or remote resource security policies.

### Steps to Reproduce
1. Update VS Code to the latest version.
2. Connect to a remote Linux machine using the `Remote - SSH` extension.
3. Open a remote project.
4. Observe the Activity Bar and Editor UI: specific extension icons (like Todo Tree, CMake) are missing or broken.
5. Open Developer Tools (`Cmd+Option+I`) and look at the Console.

### Logs / Error Messages
Here are the exact errors from the DevTools console:

Access to image at 'vscode-managed-remote-resource://window:1/home/.../.vscode-server/extensions/gruntfuggly.todo-tree-0.0.226/resources/todo-tree-container.svg?authority=ssh-remote%2Bdev&scheme=vscode-remote' from origin 'vscode-file://vscode-app' has been blocked by CORS policy: Cross origin requests are only supported for protocol schemes: chrome, chrome-extension, chrome-untrusted, data, http, https, vscode-file, vscode-remote-resource, vscode-webview.

Failed to load resource: net::ERR_FAILED

Access to font at 'vscode-managed-remote-resource://window:1/home/.../.vscode-server/extensions/ms-vscode.cmake-tools-1.23.52/res/product-icons.woff2?authority=ssh-remote%2Bdev&scheme=vscode-remote' from origin 'vscode-file://vscode-app' has been blocked by CORS policy.

### Environment
* **Local OS:** macOS
* **Remote OS:** Linux (SSH)
* **Extensions affected:** Todo Tree, CMake Tools, GitLens, Gerrit, etc.

Remote OS version: Linux x64 5.4.0-216-generic
```

---

## P24

### Issue B

```text
run_in_terminal tool truncates large input streams to integrated terminal

This happens with all shell (zsh, bash, fish, etc.). This bug might relate to #[ref]

1. Open vscode (insiders)
2. Open new chat, repeat the prompt below twice (This only occurs from the second time onwards a long snippet is "flooded" into the same terminal)
3. Ask `paste this into the terminal:`

4. Observe output truncated.
5. Here's the log of tool call:

I noticed from second time, the snippet is "pasted word by word", which looks similar to paste lag. I think terminal stream can fix this by "accept the raw text blindly" instead of doing some "insert" behavior.

-----------------------

Remote OS version: Linux arm64 6.12.65-linuxkit
```

### Fix (pull request)

**Use bracketed paste mode for `run_in_terminal` tool**

```text
fixes #[ref]
```

`src/vs/workbench/contrib/terminal/browser/terminal.ts` (modified, +1/-1)

```diff
@@ -1154,7 +1154,7 @@ export interface ITerminalInstance extends IBaseTerminalInstance {
 	 */
 	sendPath(originalPath: string | URI, shouldExecute: boolean): Promise<void>;
 
-	runCommand(command: string, shouldExecute?: boolean, commandId?: string): Promise<void>;
+	runCommand(command: string, shouldExecute?: boolean, commandId?: string, bracketedPasteMode?: boolean): Promise<void>;
 
 	/**
 	 * Takes a path and returns the properly escaped path to send to a given shell. On Windows, this
```

`src/vs/workbench/contrib/terminal/browser/terminalInstance.ts` (modified, +6/-5)

```diff
@@ -974,7 +974,7 @@ export class TerminalInstance extends Disposable implements ITerminalInstance {
 		});
 	}
 
-	async runCommand(commandLine: string, shouldExecute: boolean, commandId?: string): Promise<void> {
+	async runCommand(commandLine: string, shouldExecute: boolean, commandId?: string, forceBracketedPasteMode?: boolean): Promise<void> {
 		let commandDetection = this.capabilities.get(TerminalCapability.CommandDetection);
 		const siInjectionEnabled = this._configurationService.getValue(TerminalSettingId.ShellIntegrationEnabled) === true;
 		const timeoutMs = getShellIntegrationTimeout(
@@ -1020,8 +1020,9 @@ export class TerminalInstance extends Disposable implements ITerminalInstance {
 			// is being evaluated
 			await timeout(100);
 		}
-		// Use bracketed paste mode only when not running the command
-		await this.sendText(commandLine, shouldExecute, !shouldExecute);
+		// By default, use bracketed paste mode only when not running the command; callers can override
+		// this by explicitly enabling it via the bracketedPasteMode argument.
+		await this.sendText(commandLine, shouldExecute, !shouldExecute || forceBracketedPasteMode);
 	}
 
 	detachFromElement(): void {
@@ -1344,10 +1345,10 @@ export class TerminalInstance extends Disposable implements ITerminalInstance {
 		this.focus(force);
 	}
 
-	async sendText(text: string, shouldExecute: boolean, bracketedPasteMode?: boolean): Promise<void> {
+	async sendText(text: string, shouldExecute: boolean, forceBracketedPasteMode?: boolean): Promise<void> {
 		// Apply bracketed paste sequences if the terminal has the mode enabled, this will prevent
 		// the text from triggering keybindings and ensure new lines are handled properly
-		if (bracketedPasteMode && this.xterm?.raw.modes.bracketedPasteMode) {
+		if (forceBracketedPasteMode && this.xterm?.raw.modes.bracketedPasteMode) {
 			text = `\x1b[200~${text}\x1b[201~`;
 		}
```

`src/vs/workbench/contrib/terminalContrib/chatAgentTools/browser/executeStrategy/basicExecuteStrategy.ts` (modified, +1/-1)

```diff
@@ -129,7 +129,7 @@ export class BasicExecuteStrategy extends Disposable implements ITerminalExecute
 			// occurs.
 			this._log(`Executing command line \`${commandLine}\``);
 			markerRecreation.dispose();
-			this._instance.sendText(commandLine, true);
+			this._instance.sendText(commandLine, true, true);
 
 			// Wait for the next end execution event - note that this may not correspond to the actual
 			// execution requested
```

`src/vs/workbench/contrib/terminalContrib/chatAgentTools/browser/executeStrategy/noneExecuteStrategy.ts` (modified, +1/-1)

```diff
@@ -84,7 +84,7 @@ export class NoneExecuteStrategy extends Disposable implements ITerminalExecuteS
 			this._log(`Executing command line \`${commandLine}\``);
 			markerRecreation.dispose();
 			const startLine = this._startMarker.value?.line;
-			this._instance.sendText(commandLine, true);
+			this._instance.sendText(commandLine, true, true);
 
 			// Wait for the cursor to move past the command line before
 			// starting idle detection. Without this, the idle poll may
```

`src/vs/workbench/contrib/terminalContrib/chatAgentTools/browser/executeStrategy/richExecuteStrategy.ts` (modified, +1/-1)

```diff
@@ -85,7 +85,7 @@ export class RichExecuteStrategy extends Disposable implements ITerminalExecuteS
 			// Execute the command
 			this._log(`Executing command line \`${commandLine}\``);
 			markerRecreation.dispose();
-			this._instance.runCommand(commandLine, true, commandId);
+			this._instance.runCommand(commandLine, true, commandId, true);
 
 			// Wait for the terminal to idle
 			this._log('Waiting for done event');
```

### Issue A

```text
Terminal tool corrupts multiline commands exceeding 1024 bytes

## Bug

The terminal tool (`run_in_terminal`) corrupts **any multiline command exceeding 1024 bytes**. After byte 1024, content wraps around and replays earlier buffer content, destroying the remainder of the command and leaving the shell stuck in `quote>` or `heredoc>` mode.

## Minimal Reproduction

Ask Copilot to run this in the terminal (19 lines × 55 chars + wrapper = 1077 bytes):

**Expected**: Outputs `1064`
**Actual**: L19 becomes garbled (`L19 aaaaaL02 aaa...`), closing `'` is lost, shell stuck at `quote>`

Reduce to 18 lines (1021 bytes) → works perfectly. The boundary is exactly 1024 bytes.

## Verified Facts

| Test case | Result |
|---|---|
| 18 lines × 55 chars (1021 bytes), multiline | ✅ Works |
| 19 lines × 55 chars (1077 bytes), multiline | ❌ Corrupts at byte 1024 |
| Same 20-line content via `$'...\n...'` (1156 bytes, single-line) | ✅ Works |
| Single line of 2000+ chars | ✅ Works |
| `cat 1024 bytes | ❌ Corrupts at byte 1024 |
| `python3 -c "..."` multiline > 1024 bytes | ❌ Corrupts at byte 1024 |

The corruption only affects **multiline** commands (containing literal newline characters) and always occurs at **exactly byte 1024**.

## Why This Is a Serious Problem

The failure mode is **cascading and difficult to recover from**:

1. **Silent corruption**: The tool reports success ("The tool simplified the command to...") but the shell receives garbled data. The agent has no way to detect this before it happens.

2. **Shell gets permanently stuck**: The closing delimiter (`'`, `"`, `EOF`) is lost in the corruption, so the shell enters `quote>` or `heredoc>` mode. Every subsequent command the agent sends is swallowed as continuation of the broken quote — the terminal is bricked until a new one is opened.

3. **Extremely common trigger**: 1024 bytes is a very low threshold. Any of these routine operations can exceed it:
 - `gh issue create --body '...'` or `gh pr create --body '...'` with a detailed description
 - Heredoc writes (`cat > file << 'EOF'`)
 - Inline Python/Node scripts (`python3 -c "..."`)
 - Any multiline shell script pasted to the terminal

4. **Hard to diagnose**: The garbled output looks like random gibberish — fragments of earlier content mixed with later content. Without knowing about the 1024-byte boundary, this appears to be a non-deterministic, unreproducible glitch. (We initially filed and closed a report as "unreproducible" before discovering the byte-count trigger.)

5. **Recovery makes things worse**: When the agent sees an error or stuck shell, it typically retries. But the terminal is stuck in quote mode, so retries just feed more text into the broken quote, creating increasingly bizarre output and wasting tokens.

## Root Cause Hypothesis

The terminal tool uses a different input mechanism for multiline commands (likely bracketed paste or line-by-line writing to the PTY) compared to single-line commands. This multiline path appears to use a **1024-byte buffer** — a classic `PIPE_BUF` or PTY canonical-mode buffer size — that wraps on overflow rather than flushing and continuing.

## Environment

- VS Code Insiders
- macOS
- zsh
- Copilot agent mode (Claude)
```

---

## P25

### Issue B

```text
PowerShell terminal auto-approve misparses --arg=value options and prompts for approval despite matching allowlist

1. Add a `git show` allow rule to `chat.tools.terminal.autoApprove`, for example:

2. Using the chat terminal tool in a PowerShell-backed terminal, run:

3. Observe that VS Code asks for approval even though the command matches the `git show` allowlist rule.

4. Check the terminal log. The command is parsed as two subcommands:

5. Compare with this workaround command:

6. Observe that the quoted version is parsed as a single subcommand and auto-approves correctly.

Expected behavior:

The original command should be treated as a single PowerShell subcommand and auto-approved by the existing `git show` allowlist rule.

Actual behavior:

The auto-approve analyzer drops the `fuller` value from `--format=fuller`, splits the commit hash into a separate pseudo-command, and treats the overall command as not auto-approved.

Relevant log excerpt:

Additional context:

- There are no `matchCommandLine: true` entries involved in this repro. The existing `git show` subcommand allowlist rule should be enough.
- This appears to be in VS Code's terminal auto-approve parsing rather than in the allowlist regex itself.
- Possibly related, but not the same repro: #[ref], #[ref], #[ref], #[ref]
```

### Fix (pull request)

**Fix terminal auto-approve splitting commands at `--flag=value` in powershell**

```text
Resolves: #[ref]
/cc @meganrogge 

Easy repro on windows powershell , set `git log` as entry to `"chat.tools.terminal.autoApprove": {` in settings.json

Before: 
<img width="1649" height="995" alt="image" src="https://github.com/user-attachments/assets/a5160bfd-cb14-4a1f-87a3-f3c3f22720cc" />

After: 
<img width="1894" height="1157" alt="image" src="https://github.com/user-attachments/assets/dd2076b8-7114-46f5-bd58-621158a9be3f" />

What the problem was: 
* When Copilot proposes a PowerShell command that contains a POSIX-style
`--flag=value` argument (very common: `git log --format="…"` etc.), the terminal auto-approve flow splits the command line incorrectly and refuses to auto-approve commands that should match the user's allow rules.

* Likely upstream `tree-sitter-powershell` grammar: `word=` at command-argument position is parsed as an assignment
expression, which terminates the containing command. So `git log --format="a|b" HEAD -1` becomes roughly
`["git log --format", "b\" HEAD -1"]` instead of one `git log` command.

What this PR does: 
Replaces the `=` in PowerShell `--flag=value` argument patterns with a space so the tree-sitter PowerShell grammar treats the argument as a normal command parameter. Character positions and overall length are preserved so node ranges from the parsed (masked) tree can be used to slice the original command line.

* In `extractSubCommands`, for PowerShell only, mask `--flag=` / `-flag=` to `--flag ` / `-flag ` before parsing. The replacement is length-preserving, so node start/end indices from the parsed (masked) tree still index correctly into the original command line — we slice the original so the returned sub-commands keep the user-visible `=`.

* I believe we do similar with `CommandLinePwshChainOperatorRewriter`, which works around a separate
gap in the same grammar (chain operators / `&&`).


Long term:
I've added TODO to remove "workaround" once issue is addressed in https://github.com/airbus-cert/tree-sitter-powershell

@alexr00 Is the protocol for tree-sitter that we file issue under airbus first, then we update https://github.com/microsoft/vscode-tree-sitter-wasm and eventually update https://github.com/microsoft/vscode-tree-sitter-wasm in core?
```

`src/vs/workbench/contrib/terminalContrib/chatAgentTools/browser/treeSitterCommandParser.ts` (modified, +26/-0)

```diff
@@ -17,6 +17,23 @@ export const enum TreeSitterCommandParserLanguage {
 	PowerShell = 'powershell',
 }
 
+/**
+ * Matches a PowerShell command token of the form `-flag=` or `--flag=` at the
+ * start of input or following whitespace. Used to work around a tree-sitter
+ * PowerShell grammar limitation where POSIX-style `--flag=value` arguments
+ * (e.g. `git log --format="a|b"`) are parsed as assignment expressions and
+ * truncate the surrounding command.
+ *
+ * See #[ref]
+ * TODO: Remove once upstream tree-sitter PowerShell grammer is updated.
+ */
+const pwshFlagEqualsRegex = /(^|\s)(-{1,2}[\w-]+)=/g;
+
+// TODO: Remove once upstream tree-sitter PowerShell grammer is updated.
+function maskPwshFlagEquals(commandLine: string): string {
+	return commandLine.replace(pwshFlagEqualsRegex, (_, pre, flag) => `${pre}${flag} `);
+}
+
 export class TreeSitterCommandParser extends Disposable {
 	private readonly _parser: Lazy<Promise<Parser>>;
 	private readonly _treeCache = this._register(new TreeCache());
@@ -32,6 +49,15 @@ export class TreeSitterCommandParser extends Disposable {
 	}
 
 	async extractSubCommands(languageId: TreeSitterCommandParserLanguage, commandLine: string): Promise<string[]> {
+		if (languageId === TreeSitterCommandParserLanguage.PowerShell) {
+			const masked = maskPwshFlagEquals(commandLine);
+			if (masked !== commandLine) {
+				const captures = await this._queryTree(languageId, masked, '(command) @command');
+				// Masked command line has identical character positions, so slice the original
+				// to preserve the user-visible text (including the `=` characters).
+				return captures.map(e => commandLine.substring(e.node.startIndex, e.node.endIndex));
+			}
+		}
 		const captures = await this._queryTree(languageId, commandLine, '(command) @command');
 		return captures.map(e => e.node.text);
 	}
```

`src/vs/workbench/contrib/terminalContrib/chatAgentTools/test/electron-browser/treeSitterCommandParser.test.ts` (modified, +19/-0)

```diff
@@ -179,6 +179,25 @@ suite('TreeSitterCommandParser', () => {
 				test('nested try-catch-finally', () => t('try { try { Get-Content "file" } catch { throw } } catch { Write-Error "outer" } finally { Write-Host "cleanup" }', ['Get-Content "file"', 'Write-Error "outer"', 'Write-Host "cleanup"']));
 				test('parallel processing', () => t('1..10 | ForEach-Object -Parallel { Start-Sleep 1; Write-Host $_ } ; Get-Date', ['1..10 ', 'ForEach-Object -Parallel { Start-Sleep 1; Write-Host $_ }', 'Start-Sleep 1', 'Write-Host $_', 'Get-Date']));
 			});
+
+			// #[ref]
+			// The upstream tree-sitter-powershell grammar parses POSIX-style
+			// `--flag=value` arguments as assignment expressions and truncates
+			// the surrounding command. The parser masks the `=` before parsing
+			// so these arguments are preserved as part of the sub-command.
+			suite('POSIX-style `--flag=value` arguments', () => {
+				test('double-dash flag with quoted value', () => t('git log --format="abc"', ['git log --format="abc"']));
+				test('double-dash flag with value containing pipe', () => t('git log --format="a|b"', ['git log --format="a|b"']));
+				test('double-dash flag with single-quoted value', () => t(`git log --format='%h|%s'`, [`git log --format='%h|%s'`]));
+				test('multiple flag=value arguments', () => t('git log --format="%h" --date=short HEAD -1', ['git log --format="%h" --date=short HEAD -1']));
+				test('chained git log with format containing pipes', () => t(
+					'git log --format="%h|%s|%an|%ad" --date=short dff523fc450 -1; git log --format="%h|%s|%an|%ad" --date=short 0a541d056d3 -1',
+					[
+						'git log --format="%h|%s|%an|%ad" --date=short dff523fc450 -1',
+						'git log --format="%h|%s|%an|%ad" --date=short 0a541d056d3 -1',
+					]
+				));
+			});
 		});
 
 		suite('all shells', () => {
```

### Issue A

```text
PowerShell auto approve incorrectly parsing command

Issue in powershell tree sitter grammar?
```

---

## P26

### Issue B

```text
Quick open: cannot type `Space` after `debug`

1. open quick open
2. type `debug`
3. press `Space` key

=> nothing happens

Bisect shows this range: https://github.com/microsoft/vscode/compare/74c4ecddf7eabe656235ad6be1d0d862a68cdeb7...334fc2cacab296fd70fd2b999204ead4405662ff
```

### Fix (pull request)

**Fix Space key triggering checkbox toggle when typing in quick open input**

```text
The Space keybinding for `quickInput.toggleCheckbox` was matching when the input box was focused, preventing users from typing spaces in quick open.

## Changes

The `when` clause for `quickInput.toggleCheckbox` now explicitly includes `InputFocusedContext.negate()`:

```typescript
registerQuickPickCommandAndKeybindingRule(
	{
		id: 'quickInput.toggleCheckbox',
		when: ContextKeyExpr.and(
			inQuickInputContext,
			ContextKeyExpr.or(
				ContextKeyExpr.equals(quickInputTypeContextKeyValue, QuickInputType.QuickPick),
				ContextKeyExpr.equals(quickInputTypeContextKeyValue, QuickInputType.QuickTree),
			),
			InputFocusedContext.negate()  // Only trigger when input not focused
		),
		primary: KeyCode.Space,
		// ...
	}
);
```

This prevents the override of the default `when` conditions set by `registerQuickPickCommandAndKeybindingRule()` and follows the same pattern as `quickInput.acceptInBackground`.

<!-- START COPILOT ORIGINAL PROMPT -->



<details>

<summary>Original prompt</summary>

> 
> ----
> 
> *This section details on the original issue you should resolve*
> 
> <issue_title>Can't type space in quick open</issue_title>
> <issue_description>I get this whenever I type a space in quick open
> 
> ```
> 2026-01-02 19:32:22.449 [info] [Window] [KeybindingService]: | Resolving [Space]
> 2026-01-02 19:32:22.449 [info] [Window] [KeybindingService]: \ From 8 keybinding entries, matched quickInput.toggleCheckbox, when: inQuickInput && quickInputType == 'quickPick' || inQuickInput && quickInputType == 'quickTree', source: built-in.
> 2026-01-02 19:32:22.450 [info] [Window] [KeybindingService]: + Invoking command quickInput.toggleCheckbox.
> ```
> 
> #[ref]?</issue_description>
> 
> ## Comments on the Issue (you are @copilot in this section)
> 
> <comments>
> <comment_new><author>@TylerLeonhardt</author><body>
> 🤦‍♂️
> 
> This was supposed to apply when the input box was not focused.</body></comment_new>
> </comments>
> 


</details>



<!-- START COPILOT CODING AGENT SUFFIX -->

- Fixes #[ref]

<!-- START COPILOT CODING AGENT TIPS -->
---

✨ Let Copilot coding agent [set things up for you](https://github.com/microsoft/vscode/issues/new?title=✨+Set+up+Copilot+instructions&body=Configure%20instructions%20for%20this%20repository%20as%20documented%20in%20%5BBest%20practices%20for%20Copilot%20coding%20agent%20in%20your%20repository%5D%28https://gh.io/copilot-coding-agent-tips%29%2E%0A%0A%3COnboard%20this%20repo%3E&assignees=copilot) — coding agent works faster and does higher quality work when set up for your repo.
```

`src/vs/platform/quickinput/browser/quickInputActions.ts` (modified, +8/-0)

```diff
@@ -260,6 +260,14 @@ registerQuickInputCommandAndKeybindingRule(
 registerQuickPickCommandAndKeybindingRule(
 	{
 		id: 'quickInput.toggleCheckbox',
+		when: ContextKeyExpr.and(
+			inQuickInputContext,
+			ContextKeyExpr.or(
+				ContextKeyExpr.equals(quickInputTypeContextKeyValue, QuickInputType.QuickPick),
+				ContextKeyExpr.equals(quickInputTypeContextKeyValue, QuickInputType.QuickTree),
+			),
+			InputFocusedContext.negate()
+		),
 		primary: KeyCode.Space,
 		handler: accessor => {
 			const quickInputService = accessor.get(IQuickInputService);
```

### Issue A

```text
Can't type space in quick quick

I get this whenever I type a space in quick open

#[ref]?
```

---

## P27

### Issue B

```text
Configure Tools window closes on scroll

- Copilot Chat Extension Version:
- VS Code Version: 1.111.0 (Universal) (Commit: ce099c1ed25d9eb3076c11e4a280f3eb52b4fbeb)
- OS Version: Darwin arm64 25.3.0
- Feature (e.g. agent/edit/ask mode): Configure Tools
- Selected model (e.g. GPT 4.1, Claude 3.7 Sonnet): GPT-5.4
- Logs: Doesn't show any logs?

1. Open the `Configure Tools` selector next to the model selector
2. Scroll the tools list. Nothing unusual happens.
3. Select or unselect any of the tools.
4. Scroll the tools list. the `Configure Tools` window unexpectedly closes 😢 

When selecting `GitHub Copilot Log` in the output tab, no logs are shown. I also opened the developer tools and reproduced the bug, no errors are shown there either.

This is really annoying because I constantly have to readjust the tools anyway (which in itself is extremely cumbersome and annoying). But this bug makes it even harder to do so.

Find a screen recording attached that shows the bug.

https://github.com/user-attachments/assets/8b6b9380-9634-478e-872a-eb5f64804b97
```

### Fix (pull request)

**feat: enhance focus management in QuickInput components to prevent focus loss on element disposal**

```text
Fixes #[ref]

<!-- Thank you for submitting a Pull Request. Please:
* Read our Pull Request guidelines:
  https://github.com/microsoft/vscode/wiki/How-to-Contribute#pull-requests
* Associate an issue with the Pull Request.
* Ensure that the code is up-to-date with the `main` branch.
* Include a description of the proposed changes and how to test them.
-->
```

`src/vs/platform/quickinput/browser/quickInputList.ts` (modified, +21/-4)

```diff
@@ -321,14 +321,26 @@ class QuickInputAccessibilityProvider implements IListAccessibilityProvider<IQui
 	}
 }
 
-abstract class BaseQuickInputListRenderer<T extends IQuickPickElement> implements ITreeRenderer<T, void, IQuickInputItemTemplateData> {
+abstract class BaseQuickInputListRenderer<T extends IQuickPickElement> extends Disposable implements ITreeRenderer<T, void, IQuickInputItemTemplateData> {
 	abstract templateId: string;
 
+	private readonly _onDidDisposeFocusedElement = this._register(new Emitter<void>());
+
+	/**
+	 * This event is emitted when the renderer disposes an element that has focus.
+	 * This allows the list to re-focus itself and prevent focus from being lost
+	 * (potentially causing quickinput to dismiss itself) when an element is
+	 * removed while focused.
+	 */
+	readonly onDidDisposeFocusedElement = this._onDidDisposeFocusedElement.event;
+
 	constructor(
 		private readonly hoverDelegate: IHoverDelegate | undefined,
 		private readonly toggleStyles: IToggleStyles,
 		private readonly contextMenuService: IContextMenuService
-	) { }
+	) {
+		super();
+	}
 
 	// TODO: only do the common stuff here and have a subclass handle their specific stuff
 	renderTemplate(container: HTMLElement): IQuickInputItemTemplateData {
@@ -392,6 +404,9 @@ abstract class BaseQuickInputListRenderer<T extends IQuickPickElement> implement
 	}
 
 	disposeElement(_element: ITreeNode<IQuickPickElement, void>, _index: number, data: IQuickInputItemTemplateData): void {
+		if (dom.isAncestorOfActiveElement(data.entry)) {
+			this._onDidDisposeFocusedElement.fire();
+		}
 		data.toDisposeElement.clear();
 		data.toolBar.setActions([]);
 	}
@@ -746,8 +761,8 @@ export class QuickInputList extends Disposable {
 	) {
 		super();
 		this._container = dom.append(this.parent, $('.quick-input-list'));
-		this._separatorRenderer = instantiationService.createInstance(QuickPickSeparatorElementRenderer, hoverDelegate, this.styles.toggle);
-		this._itemRenderer = instantiationService.createInstance(QuickPickItemElementRenderer, hoverDelegate, this.styles.toggle);
+		this._separatorRenderer = this._register(instantiationService.createInstance(QuickPickSeparatorElementRenderer, hoverDelegate, this.styles.toggle));
+		this._itemRenderer = this._register(instantiationService.createInstance(QuickPickItemElementRenderer, hoverDelegate, this.styles.toggle));
 		this._tree = this._register(instantiationService.createInstance(
 			WorkbenchObjectTree<IQuickPickElement, void>,
 			'QuickInput',
@@ -786,6 +801,8 @@ export class QuickInputList extends Disposable {
 			}
 		));
 		this._tree.getHTMLElement().id = id;
+		this._register(this._itemRenderer.onDidDisposeFocusedElement(() => this._tree.domFocus()));
+		this._register(this._separatorRenderer.onDidDisposeFocusedElement(() => this._tree.domFocus()));
 		this._registerListeners();
 	}
```

`src/vs/platform/quickinput/browser/tree/quickInputTreeController.ts` (modified, +10/-3)

```diff
@@ -117,6 +117,9 @@ export class QuickInputTreeController extends Disposable {
 				identityProvider: new QuickInputTreeIdentityProvider()
 			}
 		));
+		this._register(this._renderer.onDidDisposeFocusedElement(() => {
+			this._tree.domFocus();
+		}));
 		this.registerCheckboxStateListeners();
 		this.registerOnDidChangeFocus();
 	}
@@ -297,18 +300,22 @@ export class QuickInputTreeController extends Disposable {
 		}));
 
 		this._register(this._checkboxStateHandler.onDidChangeCheckboxState(e => {
-			this.updateCheckboxState(e.item, e.checked === true);
+			this.updateCheckboxState(e.item, e.checked === true, true);
+			this._tree.setFocus([e.item]);
+			this._tree.setSelection([e.item]);
 		}));
 	}
 
-	private updateCheckboxState(item: IQuickTreeItem, newState: boolean): void {
+	private updateCheckboxState(item: IQuickTreeItem, newState: boolean, skipItemRerender = false): void {
 		if ((item.checked ?? false) === newState) {
 			return; // No change
 		}
 
 		// Handle checked item
 		item.checked = newState;
-		this._tree.rerender(item);
+		if (!skipItemRerender) {
+			this._tree.rerender(item);
+		}
 
 		// Handle children of the checked item
 		const updateSet = new Set<IQuickTreeItem>();
```

`src/vs/platform/quickinput/browser/tree/quickInputTreeRenderer.ts` (modified, +13/-0)

```diff
@@ -48,6 +48,16 @@ export class QuickInputTreeRenderer<T extends IQuickTreeItem> extends Disposable
 	static readonly ID = 'quickInputTreeElement';
 	templateId = QuickInputTreeRenderer.ID;
 
+	private readonly _onDidDisposeFocusedElement = this._register(new Emitter<void>());
+
+	/**
+	 * This event is emitted when the renderer disposes an element that has focus.
+	 * This allows the list to re-focus itself and prevent focus from being lost
+	 * (potentially causing quickinput to dismiss itself) when an element is
+	 * removed while focused.
+	 */
+	public readonly onDidDisposeFocusedElement = this._onDidDisposeFocusedElement.event;
+
 	constructor(
 		private readonly _hoverDelegate: IHoverDelegate | undefined,
 		private readonly _buttonTriggeredEmitter: Emitter<IQuickTreeItemButtonEvent<T>>,
@@ -172,6 +182,9 @@ export class QuickInputTreeRenderer<T extends IQuickTreeItem> extends Disposable
 	}
 
 	disposeElement(_element: ITreeNode<T, IQuickTreeFilterData>, _index: number, templateData: IQuickTreeTemplateData, _details?: ITreeElementRenderDetails): void {
+		if (dom.isAncestorOfActiveElement(templateData.entry)) {
+			this._onDidDisposeFocusedElement.fire();
+		}
 		templateData.toDisposeElement.clear();
 		templateData.actionBar.setActions([]);
 	}
```

### Issue A

```text
configure tools quick pick auto closes when scrolled

1. create a new custom agent
2. click on `configure tools`
3. select built in, then scroll down through the github mcp tool list

🐛 quick pick closes
```

---

## P28

### Issue B

```text
Worktree trust prompts appear while working

I now get trust prompts for worktrees while I'm working on VS Code on the latest Insiders. When I opened VS Code, I got a dialog per worktree. I don't use any of these worktrees anymore, so I just pressed Cancel on all of them. A few minutes later, I'm not sure which new process started, but three more worktree dialogs showed up.
```

### Fix (pull request)

**Git - fix bug causing multiple resource trust dialogs when worktrees are present**

```text
Fixes #[ref]
```

`extensions/git/src/model.ts` (modified, +5/-3)

```diff
@@ -643,10 +643,13 @@ export class Model implements IRepositoryResolver, IBranchProtectionProviderRegi
 				return;
 			}
 
-			// Repository trust check
+			// Get .git path and real path
+			const [dotGit, repositoryRootRealPath] = await Promise.all([this.git.getRepositoryDotGit(repositoryRoot), this.getRepositoryRootRealPath(repositoryRoot)]);
+
+			// Check that the location of the .git folder is trusted
 			const result = await workspace.requestResourceTrust({
 				message: l10n.t('You are opening a repository from a location that is not trusted. Do you trust the authors of the files in the repository you are opening?'),
-				uri: Uri.file(repoPath),
+				uri: Uri.file(dotGit.commonPath ?? dotGit.path),
 			} satisfies ResourceTrustRequestOptions);
 
 			if (!result) {
@@ -655,7 +658,6 @@ export class Model implements IRepositoryResolver, IBranchProtectionProviderRegi
 			}
 
 			// Open repository
-			const [dotGit, repositoryRootRealPath] = await Promise.all([this.git.getRepositoryDotGit(repositoryRoot), this.getRepositoryRootRealPath(repositoryRoot)]);
 			const gitRepository = this.git.open(repositoryRoot, repositoryRootRealPath, dotGit, this.logger);
 			const repository = new Repository(gitRepository, this, this, this, this, this, this, this.globalState, this.logger, this.telemetryReporter, this._repositoryCache);
```

### Issue A

```text
Git - multiple resource trust dialogs when opening a repository with worktrees

1. Have a git repository that has multiple worktrees
2. Ensure that the repository folder is trusted
3. Ensure that the folder containing the worktrees is not trusted
4. Open the git repository folder in VS Code 

Expected: No resource trust dialog is shown
Actual: A resource trust dialog is shown for each worktree
```

---

## P29

### Issue B

```text
[Error] [GitHub.copilot-chat] unhandlederror-An unexpected error occurred: {"type":"networkError","reason":"Please check your fire...

## Error Message
`

## Stack Trace
&nbsp;&nbsp;&nbsp;&nbsp;at Object.n [as fromUnknown] (../src/util/common/errors.ts:19:9) 
&nbsp;&nbsp;&nbsp;&nbsp;at bbr (../src/extension/xtab/node/xtabProvider.ts:1758:55) 
&nbsp;&nbsp;&nbsp;&nbsp;at mapChatFetcherErrorToNoNextEditReason (../src/extension/xtab/node/xtabProvider.ts:961:39) 
&nbsp;&nbsp;&nbsp;&nbsp;at async ag._streamEditsImpl (../src/extension/xtab/node/xtabProvider.ts:1002:22) 
&nbsp;&nbsp;&nbsp;&nbsp;at async ag.streamEdits (../src/extension/xtab/node/xtabProvider.ts:835:10) 
&nbsp;&nbsp;&nbsp;&nbsp;at async ag.streamEditsWithFiltering (../src/extension/xtab/node/xtabProvider.ts:790:10) 
&nbsp;&nbsp;&nbsp;&nbsp;at async ag.doGetNextEditWithSelection (../src/extension/xtab/node/xtabProvider.ts:562:9) 
&nbsp;&nbsp;&nbsp;&nbsp;at async ag.provideNextEdit (../src/extension/xtab/node/xtabProvider.ts:215:13) 
&nbsp;&nbsp;&nbsp;&nbsp;at async O2._executeNewNextEditRequest (../src/extension/inlineEdits/node/nextEditProvider.ts:956:13) 
&nbsp;&nbsp;&nbsp;&nbsp;at async O2.fetchNextEdit (../src/extension/inlineEdits/node/nextEditProvider.ts:702:14) 
&nbsp;&nbsp;&nbsp;&nbsp;at async O2._getNextEditCanThrow (../src/extension/inlineEdits/node/nextEditProvider.ts:427:18) 
&nbsp;&nbsp;&nbsp;&nbsp;at async O2.getNextEdit (../src/extension/inlineEdits/node/nextEditProvider.ts:305:12) 
&nbsp;&nbsp;&nbsp;&nbsp;at Timeout._onTimeout ([./src/vs/base/common/errors.ts:32:11](https://github.com/microsoft/vscode/blob/fc3def6774c76082adf699d366f31a557ce5573f/src/vs/base/common/errors.ts#L32)) 
&nbsp;&nbsp;&nbsp;&nbsp;at listOnTimeout (node::605:17) [not deminified] 
&nbsp;&nbsp;&nbsp;&nbsp;at process.processTimers (node::541:7) [not deminified]

## Details
| Property | Value |
| --- | --- |
| Bucket ID | [`b6664b01-d888-45c7-001f-01cfb00d8f8e`](https://errors.code.visualstudio.com/bucket/b6664b01-d888-45c7-001f-01cfb00d8f8e?product=VSCode&extension=GitHub.copilot-chat&commit=fc3def6774c76082adf699d366f31a557ce5573f) |
| Extension Version | 0.56.0 |
| Last Seen | Sun Jul 12 2026 23:54:30 GMT+0000 (Coordinated Universal Time) |
| Platforms | win32 |
| Product | VSCode |

---
*This issue was automatically created from the VS Code Errors Dashboard*
```

### Fix (pull request)

**fix: add unit test for copilotChatEndpoint failure scenario**

```text
This pull request introduces a new unit test for the `CopilotUtilitySmallChatEndpoint.resolve` method, which demonstrates a failure scenario when the `gpt-4o-mini` family is absent from the CAPI `/models` response.

### Changes made:
- **New Test File**: Created `copilotChatEndpoint.spec.ts` to include a test that:
  - Simulates a `/models` response lacking the `gpt-4o-mini` family.
  - Confirms that the method throws an error as expected.
  - Validates that the sibling resolver behaves correctly when the family is present.
  
- **Code Update**: Modified `copilotChatEndpoint.ts` to ensure that the method handles the absence of the family gracefully, which was previously unhandled.

This test serves to validate the root cause of issue [#[ref]](#[ref]) and ensures that the functionality is preserved in future updates.
```

`extensions/copilot/src/platform/endpoint/node/copilotChatEndpoint.ts` (modified, +11/-1)

```diff
@@ -75,7 +75,17 @@ export class CopilotUtilitySmallChatEndpoint {
 	static readonly capiFamily: string = CHAT_MODEL.GPT4OMINI;
 
 	static async resolve(modelFetcher: IModelMetadataFetcher, instantiationService: IInstantiationService): Promise<IChatEndpoint> {
-		const modelMetadata = await modelFetcher.getChatModelFromCapiFamily(CopilotUtilitySmallChatEndpoint.capiFamily);
+		let modelMetadata: IChatModelInformation;
+		try {
+			modelMetadata = await modelFetcher.getChatModelFromCapiFamily(CopilotUtilitySmallChatEndpoint.capiFamily);
+		} catch {
+			// The small family is selected client-side and may be absent from a
+			// given user's CAPI `/models` response (plan/region/rollout differences,
+			// or a server-side rename/removal). Fall back to the API-marked base
+			// utility model rather than letting the lookup throw through every
+			// `copilot-utility-small` caller.
+			modelMetadata = await modelFetcher.getCopilotUtilityModel();
+		}
 		return instantiationService.createInstance(CopilotChatEndpoint, modelMetadata);
 	}
 }
```

`extensions/copilot/src/platform/endpoint/test/node/copilotChatEndpoint.spec.ts` (added, +144/-0)

```diff
@@ -0,0 +1,144 @@
+/*---------------------------------------------------------------------------------------------
+ *  Copyright (c) Microsoft Corporation. All rights reserved.
+ *  Licensed under the MIT License. See License.txt in the project root for license information.
+ *--------------------------------------------------------------------------------------------*/
+
+import type { LanguageModelChat } from 'vscode';
+import { describe, expect, test } from 'vitest';
+import { IInstantiationService } from '../../../../util/vs/platform/instantiation/common/instantiation';
+import { CHAT_MODEL } from '../../../configuration/common/configurationService';
+import { IChatModelInformation } from '../../common/endpointProvider';
+import { IModelMetadataFetcher } from '../../node/modelMetadataFetcher';
+import { CopilotUtilityChatEndpoint, CopilotUtilitySmallChatEndpoint } from '../../node/copilotChatEndpoint';
+
+/**
+ * Builds a minimal valid chat model record as it would appear in the
+ * hydrated CAPI `/models` response.
+ */
+function chatModel(id: string, family: string, isChatFallback = false): IChatModelInformation {
+	return {
+		id,
+		vendor: 'openai',
+		name: id,
+		version: '1.0',
+		model_picker_enabled: false,
+		is_chat_default: false,
+		is_chat_fallback: isChatFallback,
+		capabilities: {
+			type: 'chat',
+			family,
+			tokenizer: 'o200k_base' as any,
+			limits: { max_prompt_tokens: 8192, max_output_tokens: 4096 },
+			supports: { streaming: undefined },
+		},
+	};
+}
+
+/**
+ * A fake `IModelMetadataFetcher` that mimics the real one's lookup semantics
+ * against an in-memory set of models, including the same error message as the
+ * real implementation when a CAPI family is absent.
+ */
+class FakeModelMetadataFetcher implements IModelMetadataFetcher {
+	private readonly _byFamily = new Map<string, IChatModelInformation[]>();
+	private _utilityModel: IChatModelInformation | undefined;
+
+	constructor(models: IChatModelInformation[]) {
+		for (const model of models) {
+			const family = model.capabilities.family;
+			const list = this._byFamily.get(family) ?? [];
+			list.push(model);
+			this._byFamily.set(family, list);
+			if (model.is_chat_fallback) {
+				this._utilityModel = model;
+			}
+		}
+	}
+
+	onDidModelsRefresh = (() => { /* noop */ }) as any;
+
+	async getAllCompletionModels(): Promise<any> { return []; }
+	async getAllChatModels(): Promise<IChatModelInformation[]> {
+		return Array.from(this._byFamily.values()).flat();
+	}
+	async getChatModelFromApiModel(_model: LanguageModelChat): Promise<IChatModelInformation | undefined> { return undefined; }
+	async getEmbeddingsModel(): Promise<any> { throw new Error('not implemented'); }
+
+	async getCopilotUtilityModel(): Promise<IChatModelInformation> {
+		if (!this._utilityModel) {
+			throw new Error('Unable to resolve Copilot utility chat model (server did not mark a chat fallback model)');
+		}
+		return this._utilityModel;
+	}
+
+	async getChatModelFromCapiFamily(family: string): Promise<IChatModelInformation> {
+		const resolved = this._byFamily.get(family)?.[0];
+		if (!resolved) {
+			throw new Error(`Unable to resolve chat model with CAPI family selection: ${family}`);
+		}
+		return resolved;
+	}
+}
+
+/**
+ * A fake instantiation service whose `createInstance` records the model
+ * metadata it was handed, so the test can assert which model the resolver
+ * ultimately selected without building the full `CopilotChatEndpoint`.
+ */
+function fakeInstantiationService(): { service: IInstantiationService; lastModel: () => IChatModelInformation | undefined } {
+	let last: IChatModelInformation | undefined;
+	const service = {
+		createInstance: (_ctor: unknown, modelMetadata: IChatModelInformation) => {
+			last = modelMetadata;
+			return { model: modelMetadata.id } as any;
+		},
+	} as unknown as IInstantiationService;
+	return { service, lastModel: () => last };
+}
+
+describe('CopilotUtilitySmallChatEndpoint.resolve (issue #[ref])', () => {
+	test('falls back to the base utility model when the gpt-4o-mini family is absent from /models', async () => {
+		// CAPI `/models` for this user contains a base chat-fallback model, but
+		// no model in the client-selected small family (gpt-4o-mini). This mirrors
+		// the plan/region/rollout differences reported in issue #[ref].
+		const fetcher = new FakeModelMetadataFetcher([
+			chatModel('gpt-4.1', 'gpt-4.1', /* isChatFallback */ true),
+		]);
+		const { service, lastModel } = fakeInstantiationService();
+
+		// Sanity: the small family really is unresolvable for this user.
+		await expect(fetcher.getChatModelFromCapiFamily(CHAT_MODEL.GPT4OMINI)).rejects.toThrow(
+			'Unable to resolve chat model with CAPI family selection: gpt-4o-mini'
+		);
+
+		// The resolver must degrade gracefully to the base utility model rather
+		// than letting the lookup throw through every copilot-utility-small caller.
+		await CopilotUtilitySmallChatEndpoint.resolve(fetcher, service);
+
+		expect(lastModel()?.id).toBe('gpt-4.1');
+	});
+
+	test('uses the gpt-4o-mini family when it is present', async () => {
+		const fetcher = new FakeModelMetadataFetcher([
+			chatModel('gpt-4o-mini', CHAT_MODEL.GPT4OMINI),
+			chatModel('gpt-4.1', 'gpt-4.1', /* isChatFallback */ true),
+		]);
+		const { service, lastModel } = fakeInstantiationService();
+
+		await CopilotUtilitySmallChatEndpoint.resolve(fetcher, service);
+
+		expect(lastModel()?.id).toBe('gpt-4o-mini');
+	});
+
+	test('sibling CopilotUtilityChatEndpoint.resolve already degrades gracefully', async () => {
+		// The sibling resolver is unaffected because it uses getCopilotUtilityModel().
+		const fetcher = new FakeModelMetadataFetcher([
+			chatModel('gpt-4.1', 'gpt-4.1', /* isChatFallback */ true),
+		]);
+		const { service, lastModel } = fakeInstantiationService();
+
+		await CopilotUtilityChatEndpoint.resolve(fetcher, service);
+
+		expect(lastModel()?.id).toBe('gpt-4.1');
+	});
+});
```

### Issue A

```text
[Error] [GitHub.copilot-chat] unhandlederror-Unable to resolve chat model with CAPI family selection: gpt-4o-mini

## Error Message
`

## Stack Trace
&nbsp;&nbsp;&nbsp;&nbsp;at XE.getChatModelFromCapiFamily (../src/platform/endpoint/node/modelMetadataFetcher.ts:187:9) 
&nbsp;&nbsp;&nbsp;&nbsp;at process.processTicksAndRejections (node::104:5) [not deminified] 
&nbsp;&nbsp;&nbsp;&nbsp;at async n.resolve (../src/platform/endpoint/node/copilotChatEndpoint.ts:78:24) 
&nbsp;&nbsp;&nbsp;&nbsp;at async Mye.generateGitCommitMessage (../src/extension/prompt/node/gitCommitMessageGenerator.ts:36:19) 
&nbsp;&nbsp;&nbsp;&nbsp;at async Fye._doGenerateCommitMessage (../src/extension/prompt/vscode-node/gitCommitMessageServiceImpl.ts:118:24)

## Details
| Property | Value |
| --- | --- |
| Bucket ID | [`de8b371d-fbd5-b6f0-e77b-21c7dfce74ff`](https://errors.code.visualstudio.com/bucket/de8b371d-fbd5-b6f0-e77b-21c7dfce74ff?product=VSCode&extension=GitHub.copilot-chat&commit=6928394f91b684055b873eecb8bc281365131f1c) |
| Extension Version | 0.52.0 |
| Last Seen | Thu Jun 11 2026 23:57:26 GMT+0000 (Coordinated Universal Time) |
| Platforms | win32 |
| Product | VSCode |

---
*This issue was automatically created from the VS Code Errors Dashboard*
```

---

## P30

### Issue B

```text
Issues with selecting multiple editor tabs in 1.129

When I Ctrl+Click to select multiple editor tabs, it does seem that they are actually selected as we can right click and see Compare Selected, but visually there's no indication that multiple have been selected. 

There's also sporadic issues when selecting multiple editors from the Explorer sidebar's Open Editors. Sometimes they select and then deselect. 

https://github.com/user-attachments/assets/72617019-6e97-4ef8-9532-3f651875c14c

I was using Ctrl and Shift click most of the time there. Sometimes single clicking to only select a single editor. 

Extensions disabled
```

### Fix (pull request)

**Adjust tab sizing and enable overflow scrolling**

```text
Size tabs to fit their content without shrinking, allowing overflow scrolling when there are more tabs than can fit in the container. This change enhances usability by preventing tab squashing.

Fixes #[ref] 
Fixes #[ref]
```

`src/vs/sessions/browser/media/style.css` (modified, +8/-6)

```diff
@@ -331,15 +331,17 @@
 	--tab-border-top-color: transparent !important;
 }
 
-/* Allow tabs to shrink when space is constrained so the close button stays
- * reachable, while still letting them grow to fit their label when there is
- * space. The default `sizing-fit` rule sets `width: 120px; min-width:
- * fit-content; flex-shrink: 0;` — clearing min-width alone leaves the tab
- * pinned at 120px and prevents it from expanding to its full content width. */
+/* Size tabs to their content and never shrink them, so that when more tabs
+ * exist than fit the container they overflow and the horizontal scrollbar
+ * appears (matching the default editor behaviour). The default `sizing-fit`
+ * rule sets `width: 120px; min-width: fit-content; flex-shrink: 0;` — pinning
+ * tabs at 120px. We instead let the width follow the label (`width: auto`)
+ * while keeping `flex-shrink: 0` so tabs keep their content width and the tab
+ * strip scrolls instead of squashing the tabs. */
 .agent-sessions-workbench .part.editor .tabs-container > .tab.sizing-fit {
 	width: auto !important;
 	min-width: 0 !important;
-	flex: 0 1 auto !important;
+	flex: 0 0 auto !important;
 }
 
 .agent-sessions-workbench .part.editor .tabs-container > .tab.sizing-fit .monaco-icon-label,
```

### Issue A

```text
Agents Window Tabs: Editor Tabs are unusable when many are open

https://github.com/user-attachments/assets/58a6d5f4-bd69-4356-b3ff-34d3adfb9e25
```

---

## P31

### Issue B

```text
Agents: Code blocks in user messages overflow parent container

ElectronBuildId: 14159160

1. Open agents window
2. Send a chat message with a code block
3. See that code block overflows the right edge of the message parent container
```

### Fix (pull request)

**Adjust tab sizing and enable overflow scrolling**

```text
Size tabs to fit their content without shrinking, allowing overflow scrolling when there are more tabs than can fit in the container. This change enhances usability by preventing tab squashing.

Fixes #[ref] 
Fixes #[ref]
```

`src/vs/sessions/browser/media/style.css` (modified, +8/-6)

```diff
@@ -331,15 +331,17 @@
 	--tab-border-top-color: transparent !important;
 }
 
-/* Allow tabs to shrink when space is constrained so the close button stays
- * reachable, while still letting them grow to fit their label when there is
- * space. The default `sizing-fit` rule sets `width: 120px; min-width:
- * fit-content; flex-shrink: 0;` — clearing min-width alone leaves the tab
- * pinned at 120px and prevents it from expanding to its full content width. */
+/* Size tabs to their content and never shrink them, so that when more tabs
+ * exist than fit the container they overflow and the horizontal scrollbar
+ * appears (matching the default editor behaviour). The default `sizing-fit`
+ * rule sets `width: 120px; min-width: fit-content; flex-shrink: 0;` — pinning
+ * tabs at 120px. We instead let the width follow the label (`width: auto`)
+ * while keeping `flex-shrink: 0` so tabs keep their content width and the tab
+ * strip scrolls instead of squashing the tabs. */
 .agent-sessions-workbench .part.editor .tabs-container > .tab.sizing-fit {
 	width: auto !important;
 	min-width: 0 !important;
-	flex: 0 1 auto !important;
+	flex: 0 0 auto !important;
 }
 
 .agent-sessions-workbench .part.editor .tabs-container > .tab.sizing-fit .monaco-icon-label,
```

### Issue A

```text
Agents: Editor tab text is scrollable within tab itself

ElectronBuildId: 14159160

1. Open Agents window
2. Open a file for any repo
3. Mouse over tab text and horizontally scroll
4. See that tab text will scroll back and forth within the tab itself

https://github.com/user-attachments/assets/cca746ec-0f59-448d-9b56-ac25dbf46253
```

---

## P32

### Issue B

```text
Unexpected mouse position when clicking in whitespace in a column

* click in the whitespace following a column in a table
* :bug: the selection goes unexpectedly to the end

https://github.com/user-attachments/assets/9679ffdd-5903-4bd2-bf25-4ca2fc927040
```

### Fix (pull request)

**sessions: use default cursor in chat list gutters**

```text
## What changed

Chat list rows in the Agents window span the full viewport width, while the .interactive-item-container is centered with a `max-width` (see `style.css`). The base list stylesheet (`list.css`) sets `cursor: pointer` on `.monaco-list.mouse-support .monaco-list-row`, so the empty gutters on either side of the centered item container showed a **pointer** cursor even though the item container itself correctly uses `cursor: default`.

This adds a scoped rule forcing `cursor: default` on chat list rows within `.agent-sessions-workbench` so the gutters match the item container.

## Why

Fixes the inconsistent pointer cursor shown in the whitespace/gutter area around chat messages.

Fixes #[ref]

## Notes for reviewers

- The rule is scoped to `.agent-sessions-workbench .interactive-list > .monaco-list.mouse-support` so it only affects the chat message list and does not leak into other lists.
```

`src/vs/sessions/browser/media/style.css` (modified, +9/-0)

```diff
@@ -492,6 +492,15 @@
 	background: transparent !important;
 }
 
+/* Chat list rows inherit the list's `cursor: pointer` (from `.monaco-list.mouse-support`),
+ * but chat requests/responses are not clickable as a whole row. Because the item container
+ * is centered with a max-width, the row extends into gutters on either side where the pointer
+ * cursor would otherwise show even though the item container itself uses `cursor: default`.
+ * Force the default cursor on the rows so the gutters match the item container. */
+.agent-sessions-workbench .interactive-list > .monaco-list.mouse-support > .monaco-scrollable-element > .monaco-list-rows > .monaco-list-row {
+	cursor: default;
+}
+
 /* Constrain content items to the same max-width, centered.
  * Scoped to the chat panel (`.part.sessionspart`) and the chat editor host
  * (`.chat-editor-relative`) so the "card style" doesn't leak into other chat
```

### Issue A

```text
Agents Window: Seeing pointer cursor in the whitespace area

Move the mouse over the whitespace:

https://github.com/user-attachments/assets/8d442915-c4d5-490d-a704-2f7114bcfccf
```

---

## P33

### Issue B

```text
Terminals created for session stick around unnecessarily

Testing #[ref]

I believe the above issue is fixed but I still believe some terminals are being eagerly created and sticking around unnecessarily.

Repro Steps (In Agents Window):
1. Create new session
2. Select an older session in the sessions list
3. Create new session
4. Select a different older session in the sessions list
5. Repeat for 5 or so sessions
6. Run `Inspect Agent Host Subscriptions`

Notice there are 6+ terminals listed even though I never interacted with any sessions or their terminals.
```

### Fix (pull request)

**Don't dispose user-revealed terminals on session switch**

```text
When switching sessions, the chat model reference is released, which triggers `_cleanupSessionTerminals` to dispose ALL tool terminals for that session. This incorrectly disposes terminals the user explicitly revealed.

Skip terminals that are in `foregroundInstances` (user-revealed) during cleanup, following the same pattern already used in background terminal completion cleanup.

Fixes #[ref]
```

`src/vs/workbench/contrib/terminalContrib/chatAgentTools/browser/tools/runInTerminalTool.ts` (modified, +13/-0)

```diff
@@ -2776,6 +2776,15 @@ export class RunInTerminalTool extends Disposable implements IToolImpl {
 		this._sessionTerminalInstances.delete(chatSessionResource);
 
 		for (const terminal of terminalsToDispose) {
+			// Only dispose if the terminal is still hidden from the user. Once
+			// the user reveals it (via the terminal panel or the outputLocation
+			// setting), it joins foregroundInstances and should persist so they
+			// can inspect/interact with it. This prevents user-revealed
+			// terminals from being destroyed when switching between sessions.
+			if (this._terminalService.foregroundInstances.includes(terminal)) {
+				this._logService.debug(`RunInTerminalTool: Skipping disposal of user-revealed terminal ${terminal.instanceId} for session ${chatSessionResource}`);
+				continue;
+			}
 			// Skip redundant map walks in onDidDispose since this session has already been removed.
 			this._terminalsBeingDisposedBySessionCleanup.add(terminal);
 			terminal.dispose();
@@ -2785,6 +2794,10 @@ export class RunInTerminalTool extends Disposable implements IToolImpl {
 		const terminalToRemove: string[] = [];
 		for (const [termId, execution] of RunInTerminalTool._activeExecutions.entries()) {
 			if (terminalsToDispose.has(execution.instance)) {
+				// Skip active executions for terminals that were preserved above
+				if (this._terminalService.foregroundInstances.includes(execution.instance)) {
+					continue;
+				}
 				execution.dispose();
 				terminalToRemove.push(termId);
 			}
```

`src/vs/workbench/contrib/terminalContrib/chatAgentTools/test/electron-browser/runInTerminalTool.test.ts` (modified, +25/-0)

```diff
@@ -2483,6 +2483,31 @@ suite('RunInTerminalTool', () => {
 			ok(runInTerminalTool.sessionTerminalAssociations.has(sessionResource2), 'Session 2 terminal association should remain');
 		});
 
+		test('should not dispose user-revealed terminals when chat session is disposed', () => {
+			const sessionId = 'test-session-revealed';
+			const mockTerminal1 = createMockTerminal(11111);
+			const mockTerminal2 = createMockTerminal(22222);
+
+			let terminal1Disposed = false;
+			let terminal2Disposed = false;
+			mockTerminal1.dispose = () => { terminal1Disposed = true; };
+			mockTerminal2.dispose = () => { terminal2Disposed = true; };
+
+			const sessionResource = LocalChatSessionUri.forSession(sessionId);
+			runInTerminalTool.sessionTerminalInstances.set(sessionResource, new Set([mockTerminal1, mockTerminal2]));
+
+			// Simulate that terminal2 was revealed by the user (it's in foregroundInstances)
+			(instantiationService.get(ITerminalService).foregroundInstances as ITerminalInstance[]).push(mockTerminal2);
+
+			chatServiceDisposeEmitter.fire({ sessionResources: [sessionResource], reason: 'cleared' });
+
+			strictEqual(terminal1Disposed, true, 'Hidden terminal should have been disposed');
+			strictEqual(terminal2Disposed, false, 'User-revealed terminal should NOT have been disposed');
+
+			// Clean up
+			(instantiationService.get(ITerminalService).foregroundInstances as ITerminalInstance[]).length = 0;
+		});
+
 		test('should handle disposal of non-existent session gracefully', () => {
 			strictEqual(runInTerminalTool.sessionTerminalAssociations.size, 0, 'No associations should exist initially');
 			chatServiceDisposeEmitter.fire({ sessionResources: [LocalChatSessionUri.forSession('non-existent-session')], reason: 'cleared' });
```

### Issue A

```text
Switching between Copilot Chat Sessions Destroys associated Terminal Sessions

Switching between Copilot Chat Sessions Destroys associated agent triggered Terminal Sessions

This is a blocker. My primary workflow is now broken. if leaving a session results in the associated terminals being lost, my agents can't do their remote work. And requires human interaction.

This could be VSCode Integrated Terminal manager doing aggressive Garbage Collection.
Copilot Chat: environment variables it adds, like copilot / copilot-debug
VS Code Git: Git askpass and auth plumbing
VS Code Terminal/Workbench: terminal GC, disposal, and session lifecycle

Maybe Terminal garbage collection on agent sessions is too aggressive? 

This is an absolute show stopper.

Current version of VSCode shows this as well as the version i'm running here.
```

---

## P34

### Issue B

```text
GHCP subagents cannot use other models except the one selected from model picker (But Copilot CLI can with just prompting)

- Copilot Chat Extension Version:
- VS Code Version: latest
- OS Version: Windows Insider build
- Feature (e.g. agent/edit/ask mode): agent
- Selected model (e.g. GPT 4.1, Claude 3.7 Sonnet): doesn't matter
- Logs:

In agent mode, select a model e.g. opus 4.5
Just prompt saying: Analysis bug #### in parallel using opus 4.6, gpt-5.4, and gemini 3 pro. Provide evidence-based analysis results.

The 3 subagents launched just use the same opus 4.5 (inherited from the parent as documentation shows).

However, copilot CLI honors the prompt request, with subagents using the specified models from the prompt.

Is this being planned to be supported in GHCP VS Code?
```

### Fix (pull request)

**Regression: Fix execution subagent model setting being ignored (#[ref])**

```text
Fixes #[ref]

A regression from commit `ef061ccb0fc` ("Rename copilot-fast/copilot-base to copilot-utility-small/copilot-utility"). That change rewrote the string branch of `ProductionEndpointProvider.getChatEndpoint()`:

- **Before:** a family string was resolved against *any* CAPI model family (`getChatModelFromFamily`).
- **After:** it only handled `copilot-utility` / `copilot-utility-small` and **threw** `Unrecognized chat endpoint family` for everything else.

### Fix
Restore arbitrary CAPI family resolution. The string branch now goes through a new `_resolveFamily()` that:
- routes the two internal utility families to their dedicated resolvers, and
- resolves any other family (e.g. `gemini-3-flash`, `gpt-5-mini`) via `getChatModelFromCapiFamily()` — the renamed successor of the old `getChatModelFromFamily()`.
```

`extensions/copilot/src/extension/prompt/node/executionSubagentToolCallingLoop.ts` (modified, +2/-2)

```diff
@@ -10,7 +10,7 @@ import { IChatHookService } from '../../../platform/chat/common/chatHookService'
 import { ChatLocation, ChatResponse } from '../../../platform/chat/common/commonTypes';
 import { ISessionTranscriptService } from '../../../platform/chat/common/sessionTranscriptService';
 import { ConfigKey, IConfigurationService } from '../../../platform/configuration/common/configurationService';
-import { ChatEndpointFamily, IEndpointProvider } from '../../../platform/endpoint/common/endpointProvider';
+import { IEndpointProvider } from '../../../platform/endpoint/common/endpointProvider';
 import { ProxyAgenticEndpoint } from '../../../platform/endpoint/node/proxyAgenticEndpoint';
 import { IFileSystemService } from '../../../platform/filesystem/common/fileSystemService';
 import { IGitService } from '../../../platform/git/common/gitService';
@@ -113,7 +113,7 @@ export class ExecutionSubagentToolCallingLoop extends ToolCallingLoop<IExecution
 	 * Get the endpoint to use for the execution subagent
 	 */
 	private async getEndpoint() {
-		const modelName = this._configurationService.getExperimentBasedConfig(ConfigKey.Advanced.ExecutionSubagentModel, this._experimentationService) as ChatEndpointFamily | undefined;
+		const modelName = this._configurationService.getExperimentBasedConfig(ConfigKey.Advanced.ExecutionSubagentModel, this._experimentationService);
 		const useAgenticProxy = this._configurationService.getExperimentBasedConfig(ConfigKey.Advanced.ExecutionSubagentUseAgenticProxy, this._experimentationService);
 		const shellType = this.terminalService.terminalShellType;
```

`extensions/copilot/src/extension/prompt/node/searchSubagentToolCallingLoop.ts` (modified, +12/-4)

```diff
@@ -9,7 +9,7 @@ import { IAuthenticationChatUpgradeService } from '../../../platform/authenticat
 import { IChatHookService } from '../../../platform/chat/common/chatHookService';
 import { ChatFetchResponseType, ChatLocation, ChatResponse } from '../../../platform/chat/common/commonTypes';import { ISessionTranscriptService } from '../../../platform/chat/common/sessionTranscriptService';
 import { ConfigKey, IConfigurationService } from '../../../platform/configuration/common/configurationService';
-import { ChatEndpointFamily, IEndpointProvider } from '../../../platform/endpoint/common/endpointProvider';
+import { IEndpointProvider } from '../../../platform/endpoint/common/endpointProvider';
 import { ProxyAgenticEndpoint } from '../../../platform/endpoint/node/proxyAgenticEndpoint';
 import { IFileSystemService } from '../../../platform/filesystem/common/fileSystemService';
 import { IGitService } from '../../../platform/git/common/gitService';
@@ -98,7 +98,7 @@ export class SearchSubagentToolCallingLoop extends ToolCallingLoop<ISearchSubage
 	 * Get the endpoint to use for the search subagent
 	 */
 	private async getEndpoint() {
-		const modelName = this._configurationService.getExperimentBasedConfig(ConfigKey.Advanced.SearchSubagentModel, this._experimentationService) as ChatEndpointFamily | undefined;
+		const modelName = this._configurationService.getExperimentBasedConfig(ConfigKey.Advanced.SearchSubagentModel, this._experimentationService);
 		const useAgenticProxy = this._configurationService.getExperimentBasedConfig(ConfigKey.Advanced.SearchSubagentUseAgenticProxy, this._experimentationService);
 
 		if (useAgenticProxy) {
@@ -110,9 +110,17 @@ export class SearchSubagentToolCallingLoop extends ToolCallingLoop<ISearchSubage
 		if (modelName) {
 			try {
 				// Try to get the specified model
-				return await this.endpointProvider.getChatEndpoint(modelName);
+				const endpoint = await this.endpointProvider.getChatEndpoint(modelName);
+				if (endpoint.supportsToolCalls) {
+					return endpoint;
+				}
+				// Model does not support tool calls, fallback to main agent endpoint.
+				// The search subagent is a tool-calling loop, and the endpoint would
+				// otherwise strip its search tools from the request body.
+				this._logService.warn(`Model ${modelName} does not support tool calls, falling back to main agent endpoint`);
+				return await this.endpointProvider.getChatEndpoint(this.options.request);
 			} catch (error) {
-				// Model not available or doesn't support tool calls, fallback to main agent
+				// Model not available, fallback to main agent
 				this._logService.warn(`Failed to get model ${modelName}, falling back to main agent endpoint: ${error}`);
 				return await this.endpointProvider.getChatEndpoint(this.options.request);
 			}
```

`extensions/copilot/src/extension/prompt/vscode-node/endpointProviderImpl.ts` (modified, +20/-4)

```diff
@@ -6,7 +6,7 @@
 import { LanguageModelChat, lm, type ChatRequest } from 'vscode';
 import { IAuthenticationService } from '../../../platform/authentication/common/authentication';
 import { IConfigurationService } from '../../../platform/configuration/common/configurationService';
-import { ChatEndpointFamily, EmbeddingsEndpointFamily, IChatModelInformation, ICompletionModelInformation, IEmbeddingModelInformation, IEndpointProvider } from '../../../platform/endpoint/common/endpointProvider';
+import { ChatEndpointFamily, ChatModelFamily, EmbeddingsEndpointFamily, IChatModelInformation, ICompletionModelInformation, IEmbeddingModelInformation, IEndpointProvider } from '../../../platform/endpoint/common/endpointProvider';
 import { AutoChatEndpoint } from '../../../platform/endpoint/node/autoChatEndpoint';
 import { IAutomodeService } from '../../../platform/endpoint/node/automodeService';
 import { CopilotChatEndpoint, CopilotUtilityChatEndpoint, CopilotUtilitySmallChatEndpoint } from '../../../platform/endpoint/node/copilotChatEndpoint';
@@ -95,11 +95,11 @@ export class ProductionEndpointProvider extends Disposable implements IEndpointP
 		return chatEndpoint;
 	}
 
-	async getChatEndpoint(requestOrFamilyOrModel: LanguageModelChat | ChatRequest | ChatEndpointFamily): Promise<IChatEndpoint> {
+	async getChatEndpoint(requestOrFamilyOrModel: LanguageModelChat | ChatRequest | ChatModelFamily): Promise<IChatEndpoint> {
 		this._logService.trace(`Resolving chat model`);
 
 		if (typeof requestOrFamilyOrModel === 'string') {
-			return this._resolveUtilityFamily(requestOrFamilyOrModel);
+			return this._resolveFamily(requestOrFamilyOrModel);
 		}
 
 		const model = 'model' in requestOrFamilyOrModel ? requestOrFamilyOrModel.model : requestOrFamilyOrModel;
@@ -134,13 +134,29 @@ export class ProductionEndpointProvider extends Disposable implements IEndpointP
 		return modelMetadata ? this.getOrCreateChatEndpointInstance(modelMetadata) : this.getChatEndpoint('copilot-utility');
 	}
 
+	/**
+	 * Resolves a chat endpoint from a family string. The internal utility
+	 * families (`copilot-utility` / `copilot-utility-small`) are routed through
+	 * their dedicated resolvers; any other value is treated as a CAPI model
+	 * family (e.g. `gemini-3-flash`, `gpt-5-mini`) and resolved directly. This
+	 * lets callers such as the execution and search subagents honor their
+	 * `*.model` override settings rather than silently falling back to the
+	 * parent model.
+	 */
+	private async _resolveFamily(family: string): Promise<IChatEndpoint> {
+		if (family === 'copilot-utility' || family === 'copilot-utility-small') {
+			return this._resolveUtilityFamily(family);
+		}
+		const modelMetadata = await this._modelFetcher.getChatModelFromCapiFamily(family);
+		return this.getOrCreateChatEndpointInstance(modelMetadata);
+	}
+
 	/**
 	 * Resolves an internal utility family (`copilot-utility-small` /
 	 * `copilot-utility`) to a concrete `CopilotChatEndpoint`. The model
 	 * selection for each family lives in the corresponding resolver
 	 * class so callers don't need to know which CAPI family backs each
 	 * purpose.
-
 	 */
 	private async _resolveUtilityFamily(family: ChatEndpointFamily): Promise<IChatEndpoint> {
 		const override = await this._resolveUtilityOverride(family);
```

`extensions/copilot/src/extension/test/vscode-node/endpoints.test.ts` (modified, +14/-0)

```diff
@@ -295,4 +295,18 @@ suite('ProductionEndpointProvider — utility model overrides', () => {
 		const endpoint = await endpointProvider.getChatEndpoint('copilot-utility');
 		assert.strictEqual(endpoint.model, 'copilot-utility');
 	});
+
+	test('arbitrary CAPI model family resolves to that model (execution/search subagent override)', async () => {
+		// Regression for #[ref]: the
+		// execution and search subagents pass their `*.model` override (e.g.
+		// 'gemini-3-flash') straight to getChatEndpoint(). It must resolve the CAPI
+		// family rather than throwing 'Unrecognized chat endpoint family' and
+		// silently falling back to the parent model.
+		const subagentModel = 'gemini-3-flash';
+		setFetcher([makeChatModel('copilot-utility'), makeChatModel(subagentModel)]);
+
+		const endpoint = await endpointProvider.getChatEndpoint(subagentModel);
+		assert.ok(endpoint instanceof CopilotChatEndpoint);
+		assert.strictEqual(endpoint.model, subagentModel);
+	});
 });
```

`extensions/copilot/src/platform/endpoint/common/endpointProvider.ts` (modified, +13/-2)

```diff
@@ -154,6 +154,16 @@ export function isCompletionModelInformation(model: IModelAPIResponse): model is
 }
 
 export type ChatEndpointFamily = 'copilot-utility' | 'copilot-utility-small';
+
+/**
+ * A model family accepted by {@link IEndpointProvider.getChatEndpoint}: either
+ * an internal utility alias ({@link ChatEndpointFamily}) or any CAPI model
+ * family id (e.g. `gemini-3-flash`, `gpt-5-mini`). The utility literals are
+ * kept for editor autocomplete while still allowing arbitrary CAPI family
+ * strings.
+ */
+export type ChatModelFamily = ChatEndpointFamily | (string & {});
+
 export type EmbeddingsEndpointFamily = 'text3small' | 'metis';
 
 export interface IEndpointProvider {
@@ -177,9 +187,10 @@ export interface IEndpointProvider {
 
 	/**
 	 * Given a chat request returns the appropriate chat endpoint to serve that request
-	 * @param requestOrFamily The chat request to get the endpoint for, the family you want the endpoint for, or the LanguageModelChat.
+	 * @param requestOrFamily The chat request to get the endpoint for, the model family you want the
+	 * endpoint for (an internal utility alias or any CAPI model family id), or the LanguageModelChat.
 	 */
-	getChatEndpoint(requestOrFamily: LanguageModelChat | ChatRequest | ChatEndpointFamily): Promise<IChatEndpoint>;
+	getChatEndpoint(requestOrFamily: LanguageModelChat | ChatRequest | ChatModelFamily): Promise<IChatEndpoint>;
 
 	/**
 	 * Get the CAPI embedding endpoint information
```

### Issue A

```text
Execution subagent setting completely ignored

- Copilot Chat Extension Version: 0.48.1
- VS Code Version: 1.124.0-insider (0035c783eccf8a2efbdb972dfe62becb51f11fc6)
- OS Version: Windows_NT x64 10.0.26200
- Feature (e.g. agent/edit/ask mode): Execution Subagent
- Selected model (e.g. GPT 4.1, Claude 3.7 Sonnet): Applicable for all (tested with GPT-5 mini and GPT-5.4 mini primarily)

The github.copilot.chat.executionSubagent.model setting is ignored completely. It default to gemini-3-flash, but even with the default setting, it always uses the model of the parent task.

I have tested with both potential formats based on #[ref] ("GPT-5 mini (copilot)" and "gpt-5-mini") with no luck.

1. Get Copilot to run the execution subagent ie. "test running the execution subagent tool"
2. Observe agent debug logs showing incorrect model usage
```

---

## P35

### Issue B

```text
Markdown preview causes loss of work for unsaved files

- VS Code Version: 1.119.1-1778521423
- VS Code Insiders Version: 1.120.0-1778611801
- OS Version: `Linux Debian 13 6.12.86+deb13-amd64 #1 SMP PREEMPT_DYNAMIC Debian 6.12.86-1 (2026-05-08) x86_64 GNU/Linux`

1. Create a new file, but do not save it.
2. Set the filetype to Markdown.
3. Type anything in to it. Do not save it.
4. (Assuming you have the default key bindings) Press ctrl+shift+V to be greeted by an entirely blank markdown preview.
5. Return to edit mode. The file is completely empty now. Your work is lost.
```

### Fix (pull request)

**Fix for using `reopen with` on dirty untitled doc incorrectly dropping file data**

```text
Fixes #[ref]

<!-- Thank you for submitting a Pull Request. Please:
* Read our Pull Request guidelines:
  https://github.com/microsoft/vscode/wiki/How-to-Contribute#pull-requests
* Associate an issue with the Pull Request.
* Ensure that the code is up-to-date with the `main` branch.
* Include a description of the proposed changes and how to test them.
-->
```

`src/vs/workbench/api/browser/mainThreadCustomEditors.ts` (modified, +12/-1)

```diff
@@ -46,6 +46,7 @@ import { IWorkingCopy, IWorkingCopyBackup, IWorkingCopySaveEvent, NO_TYPE_ID, Wo
 import { IWorkingCopyFileService, WorkingCopyFileEvent } from '../../services/workingCopy/common/workingCopyFileService.js';
 import { IWorkingCopyService } from '../../services/workingCopy/common/workingCopyService.js';
 import { IUriIdentityService } from '../../../platform/uriIdentity/common/uriIdentity.js';
+import { IUntitledTextEditorService } from '../../services/untitled/common/untitledTextEditorService.js';
 
 const enum CustomEditorModelType {
 	Custom,
@@ -100,6 +101,7 @@ export class MainThreadCustomEditors extends Disposable implements extHostProtoc
 		@IInstantiationService private readonly _instantiationService: IInstantiationService,
 		@IWebviewWorkbenchService private readonly _webviewWorkbenchService: IWebviewWorkbenchService,
 		@IUriIdentityService private readonly _uriIdentityService: IUriIdentityService,
+		@IUntitledTextEditorService private readonly _untitledTextEditorService: IUntitledTextEditorService,
 	) {
 		super();
 
@@ -419,7 +421,7 @@ export class MainThreadCustomEditors extends Disposable implements extHostProtoc
 				}
 			case CustomEditorModelType.Custom:
 				{
-					const model = MainThreadCustomEditorModel.create(this._instantiationService, this._proxyCustomEditors, viewType, resource, options, () => {
+					const model = MainThreadCustomEditorModel.create(this._instantiationService, this._proxyCustomEditors, viewType, resource, options, this._untitledTextEditorService, () => {
 						return Array.from(this.mainThreadWebviewPanels.webviewInputs)
 							.filter(editor =>
 								(editor instanceof CustomEditorInput && isEqual(editor.resource, resource))
@@ -529,6 +531,7 @@ class MainThreadCustomEditorModel extends ResourceWorkingCopy implements ICustom
 		viewType: string,
 		resource: URI,
 		options: { backupId?: string },
+		untitledTextEditorService: IUntitledTextEditorService,
 		getEditors: () => CustomEditorWebviewInput[],
 		cancellation: CancellationToken,
 	): Promise<MainThreadCustomEditorModel> {
@@ -539,6 +542,14 @@ class MainThreadCustomEditorModel extends ResourceWorkingCopy implements ICustom
 			untitledDocumentData = primaryCustomEditorInput.untitledDocumentData;
 		}
 		const { editable } = await proxy.$createCustomDocument(resource, viewType, options.backupId, untitledDocumentData, cancellation);
+
+		// Now that the extension has received the untitledDocumentData, revert
+		// the untitled text model so it is no longer tracked as a separate dirty
+		// working copy (avoids double-dirty prompts, see #[ref]).
+		if (untitledDocumentData && resource.scheme === Schemas.untitled) {
+			untitledTextEditorService.get(resource)?.revert();
+		}
+
 		return instantiationService.createInstance(MainThreadCustomEditorModel, proxy, viewType, resource, !!options.backupId, editable, !!untitledDocumentData, getEditors);
 	}
```

`src/vs/workbench/contrib/customEditor/browser/customEditorInput.ts` (modified, +0/-4)

```diff
@@ -58,10 +58,6 @@ export class CustomEditorInput extends LazilyResolvedWebviewEditorInput {
 			const untitledString = untitledTextModel?.textEditorModel?.getValue();
 			const untitledDocumentData = untitledString ? VSBuffer.fromString(untitledString) : undefined;
 
-			// If we're taking over an untitled text editor, revert it so it's no longer
-			// tracked as a dirty working copy (fixes #[ref]).
-			untitledTextModel?.revert();
-
 			const webview = accessor.get(IWebviewService).createWebviewOverlay({
 				providedViewType: init.viewType,
 				title: init.webviewTitle,
```

`src/vs/workbench/services/untitled/common/untitledTextEditorHandler.ts` (modified, +5/-1)

```diff
@@ -109,7 +109,11 @@ export class UntitledTextEditorWorkingCopyEditorHandler extends Disposable imple
 			return false;
 		}
 
-		return editor instanceof UntitledTextEditorInput && isEqual(workingCopy.resource, editor.resource);
+		// Also match editors that are not UntitledTextEditorInput but share the
+		// same untitled resource (e.g. a text-based custom editor that wraps the
+		// same underlying text model). Without this, the backup restorer would
+		// create a duplicate UntitledTextEditorInput alongside the custom editor.
+		return isEqual(workingCopy.resource, editor.resource);
 	}
 
 	createEditor(workingCopy: IWorkingCopyIdentifier): EditorInput {
```

`src/vs/workbench/services/untitled/test/browser/untitledTextEditor.test.ts` (modified, +68/-1)

```diff
@@ -8,7 +8,7 @@ import { URI } from '../../../../../base/common/uri.js';
 import { join } from '../../../../../base/common/path.js';
 import { IInstantiationService } from '../../../../../platform/instantiation/common/instantiation.js';
 import { IUntitledTextEditorService, UntitledTextEditorService } from '../../common/untitledTextEditorService.js';
-import { workbenchInstantiationService, TestServiceAccessor } from '../../../../test/browser/workbenchTestServices.js';
+import { workbenchInstantiationService, TestServiceAccessor, TestEditorInput } from '../../../../test/browser/workbenchTestServices.js';
 import { snapshotToString } from '../../../textfile/common/textfiles.js';
 import { PLAINTEXT_LANGUAGE_ID } from '../../../../../editor/common/languages/modesRegistry.js';
 import { ISingleEditOperation } from '../../../../../editor/common/core/editOperation.js';
@@ -21,6 +21,9 @@ import { DisposableStore } from '../../../../../base/common/lifecycle.js';
 import { isReadable, isReadableStream } from '../../../../../base/common/stream.js';
 import { readableToBuffer, streamToBuffer, VSBufferReadable, VSBufferReadableStream } from '../../../../../base/common/buffer.js';
 import { LanguageDetectionLanguageEventSource } from '../../../languageDetection/common/languageDetectionWorkerService.js';
+import { Schemas } from '../../../../../base/common/network.js';
+import { UntitledTextEditorWorkingCopyEditorHandler } from '../../common/untitledTextEditorHandler.js';
+import { NO_TYPE_ID } from '../../../workingCopy/common/workingCopy.js';
 import { ensureNoDisposablesAreLeakedInTestSuite } from '../../../../../base/test/common/utils.js';
 import { timeout } from '../../../../../base/common/async.js';
 
@@ -622,3 +625,67 @@ suite('Untitled text editors', () => {
 
 	ensureNoDisposablesAreLeakedInTestSuite();
 });
+
+suite('UntitledTextEditorWorkingCopyEditorHandler', () => {
+
+	const disposables = new DisposableStore();
+	let instantiationService: IInstantiationService;
+	let handler: UntitledTextEditorWorkingCopyEditorHandler;
+
+	setup(() => {
+		instantiationService = workbenchInstantiationService(undefined, disposables);
+		const accessor = instantiationService.createInstance(TestServiceAccessor);
+		disposables.add(accessor.untitledTextEditorService as UntitledTextEditorService);
+		handler = disposables.add(instantiationService.createInstance(UntitledTextEditorWorkingCopyEditorHandler));
+	});
+
+	teardown(() => {
+		disposables.clear();
+	});
+
+	test('handles only untitled working copies with no type id', () => {
+		const untitledResource = URI.from({ scheme: Schemas.untitled, path: 'Untitled-1' });
+
+		assert.strictEqual(handler.handles({ resource: untitledResource, typeId: NO_TYPE_ID }), true);
+		assert.strictEqual(handler.handles({ resource: untitledResource, typeId: 'someTypeId' }), false);
+		assert.strictEqual(handler.handles({ resource: URI.file('/test.txt'), typeId: NO_TYPE_ID }), false);
+	});
+
+	test('isOpen matches UntitledTextEditorInput with same resource', () => {
+		const untitledResource = URI.from({ scheme: Schemas.untitled, path: 'Untitled-1' });
+		const workingCopy = { resource: untitledResource, typeId: NO_TYPE_ID };
+
+		const untitledInput = disposables.add(instantiationService.createInstance(UntitledTextEditorInput, instantiationService.createInstance(TestServiceAccessor).untitledTextEditorService.create({ untitledResource })));
+		assert.strictEqual(handler.isOpen(workingCopy, untitledInput), true);
+	});
+
+	test('isOpen matches non-UntitledTextEditorInput editors with same untitled resource', () => {
+		const untitledResource = URI.from({ scheme: Schemas.untitled, path: 'Untitled-1' });
+		const workingCopy = { resource: untitledResource, typeId: NO_TYPE_ID };
+
+		// A custom editor (or any other editor type) sharing the same untitled resource
+		// should be recognized as representing this working copy to prevent duplicate
+		// tabs on backup restoration.
+		const customEditorInput = disposables.add(new TestEditorInput(untitledResource, 'customEditorType'));
+		assert.strictEqual(handler.isOpen(workingCopy, customEditorInput), true);
+	});
+
+	test('isOpen does not match editors with different resource', () => {
+		const untitledResource1 = URI.from({ scheme: Schemas.untitled, path: 'Untitled-1' });
+		const untitledResource2 = URI.from({ scheme: Schemas.untitled, path: 'Untitled-2' });
+		const workingCopy = { resource: untitledResource1, typeId: NO_TYPE_ID };
+
+		const otherInput = disposables.add(new TestEditorInput(untitledResource2, 'customEditorType'));
+		assert.strictEqual(handler.isOpen(workingCopy, otherInput), false);
+	});
+
+	test('isOpen returns false for non-untitled working copies', () => {
+		const fileResource = URI.file('/test.txt');
+		const workingCopy = { resource: fileResource, typeId: NO_TYPE_ID };
+
+		const editor = disposables.add(new TestEditorInput(fileResource, 'testType'));
+		assert.strictEqual(handler.isOpen(workingCopy, editor), false);
+	});
+
+	ensureNoDisposablesAreLeakedInTestSuite();
+});
```

### Issue A

```text
Invoking "Markdown: Toggle Preview View" irretrievably deletes unsaved source

1. Open a new, untitled Markdown tab (for me, Markdown is the default language)
2. Write some markdown, ideally including some unique string you can search for later
3. Without saving the untitled tab, invoke the `Markdown: Toggle Preview View` action (via the Command Palette, or in my case via `Ctrl+Shift+V`, a keyboard shortcut I use without thinking all the time)
4. Observe an empty markdown preview
5. Observe that your source markdown is gone forever - no trace in the History or Backup folders

https://github.com/user-attachments/assets/90e2ca06-6277-48b6-873e-8b623a392b53

I can't say exactly when I last used `Ctrl+Shift+V` on an untitled/unsaved file successfully and unfortunately I didn't notice the problem today until after I installed the latest update. It's possible the keyboard shortcut was assigned to a different command before this update but I don't remember for sure.

For now I'm going to work around this issue by reassigning the shortcut to `Markdown: Open Preview` which appears to be working fine.
```

---

## P36

### Issue B

```text
[Error] unhandlederror-Uncaught TypeError: Cannot set properties of undefined (setting 'isWrapped')

## Error Message
`

## Stack Trace
> ⚠️ **Stack not deminified** — no frames could be mapped to original source. The frames below are minified; line/column numbers refer to the bundled JavaScript, not the original TypeScript source. To deminify, either re-run the `create_issue` MCP tool with the VS Code build commit hash (and, for extension errors, the extension id + version), or call the standalone `deminify_stack` MCP tool.

`

## Details
| Property | Value |
| --- | --- |
| Bucket ID | [`6aa51f9e-3279-a10d-de34-dde0acbb4058`](https://errors.code.visualstudio.com/bucket/6aa51f9e-3279-a10d-de34-dde0acbb4058?product=VSCode&extension=core&commit=fcf604774b9f2674b473065736ee75077e256353) |
| Version | 1.125.1 |
| Commit | [`fcf60477`](https://insiders.vscode.dev/github/microsoft/vscode/tree/fcf604774b9f2674b473065736ee75077e256353) |
| Last Seen | Mon Jun 22 2026 23:47:51 GMT+0000 (Coordinated Universal Time) |
| Platforms | Windows, Mac, Linux |
| Product | VSCode |

---
*This issue was automatically created from the VS Code Errors Dashboard*
```

### Fix (pull request)

**fix: don't report failed web openTunnel as a bug assertion (fixes #[ref])**

```text
### Summary

The web embedder `openTunnel` API (`IWorkbench.workspace.openTunnel`) wrapped `remoteExplorerService.forward()` in `assertReturnsDefined()`. Because `forward()` legitimately resolves to `undefined` when a tunnel cannot be opened, the assertion throws a `BugIndicatingError` (`"Assertion Failed: Argument is undefined or null."`) that is reported to error telemetry as an unhandled product bug — even though "no tunnel could be opened" is an expected, embedder-handleable operational failure. This misclassifies an environmental failure as a VS Code defect and floods bug telemetry heavily (103k+ hits / 72k+ users across stable releases since 1.112).

Fixes #[ref]
Recommended reviewer: `@alexr00`

### Culprit Commit

> **No single culprit commit — pre-existing, long-standing misclassification (not a recent regression).** The `openTunnel` embedder API has wrapped `forward()` in `assertIsDefined`/`assertReturnsDefined` since well before the reported version 1.124.2. Bucket history shows hits in **every** tracked stable release — 1.112.0 (8,345), 1.115.0 (37,534), 1.120.0 (10,666), 1.121.0 (7,589), ... — totalling **103,718 hits / 72,164 users**, a chronic signal rather than an anomaly tied to one commit. The `recent-regression` / `stable-anomaly` labels are auto-applied dashboard heuristics. The fix targets the misclassification directly; no regression commit needs to be reverted.

### Code Flow

```mermaid
sequenceDiagram
    participant Embedder as Host page (embedder)
    participant OpenTunnel as web.main.ts openTunnel
    participant Forward as tunnelModel forward()
    participant Assert as assertReturnsDefined / assert

    Embedder->>OpenTunnel: openTunnel({ remoteAddress })
    OpenTunnel->>Forward: forward(remote, options)
    Note over Forward: ⚠️ Root cause:<br/>resolves to undefined when no tunnel<br/>can be opened (legitimate "no tunnel" value)
    Forward-->>OpenTunnel: undefined
    OpenTunnel->>Assert: assertReturnsDefined(undefined)
    Note over Assert: 💥 BugIndicatingError thrown:<br/>"Assertion Failed: Argument is undefined or null."
    Assert-->>Embedder: unhandled rejection → reported to bug telemetry
```

### Affected Files

| File | Role | Evidence |
|------|------|----------|
| `src/vs/workbench/browser/web.main.ts` | crash site + fix | L222 (pre-fix): `const tunnel = assertReturnsDefined(await remoteExplorerService.forward({...}))` — synthesizes the `BugIndicatingError` from a legitimate `undefined` |
| `src/vs/workbench/services/remote/common/tunnelModel.ts` | root cause (producer of the legitimate `undefined`) | L698-L762: `forward()`/`doForward()` typed `Promise<RemoteTunnel \| string \| undefined>`; `return noTunnelValue` (undefined) when the tunnel can't be opened / has no local address |
| `src/vs/base/common/types.ts` | assertion helper (unchanged) | L117: `assertReturnsDefined` → `assert(...)` |
| `src/vs/base/common/assert.ts` | throw origin (unchanged) | L44: `assert(false, msg)` throws `new BugIndicatingE
```

`src/vs/workbench/browser/web.main.ts` (modified, +7/-4)

```diff
@@ -5,7 +5,6 @@
 
 import { mark } from '../../base/common/performance.js';
 import { domContentLoaded, detectFullscreen, getCookieValue, getWindow } from '../../base/browser/dom.js';
-import { assertReturnsDefined } from '../../base/common/types.js';
 import { ServiceCollection } from '../../platform/instantiation/common/serviceCollection.js';
 import { ILogService, ConsoleLogger, getLogLevel, ILoggerService, ILogger } from '../../platform/log/common/log.js';
 import { ConsoleLogInAutomationLogger } from '../../platform/log/browser/log.js';
@@ -25,7 +24,7 @@ import { FileService } from '../../platform/files/common/fileService.js';
 import { Schemas, connectionTokenCookieName } from '../../base/common/network.js';
 import { IAnyWorkspaceIdentifier, IWorkspaceContextService, UNKNOWN_EMPTY_WINDOW_WORKSPACE, isTemporaryWorkspace, isWorkspaceIdentifier } from '../../platform/workspace/common/workspace.js';
 import { IWorkbenchConfigurationService } from '../services/configuration/common/configuration.js';
-import { onUnexpectedError } from '../../base/common/errors.js';
+import { onUnexpectedError, ErrorNoTelemetry } from '../../base/common/errors.js';
 import { setFullscreen } from '../../base/browser/browser.js';
 import { URI, UriComponents } from '../../base/common/uri.js';
 import { WorkspaceService } from '../services/configuration/browser/configurationService.js';
@@ -219,7 +218,7 @@ export class BrowserMain extends Disposable {
 						await remoteAuthorityResolverService.resolveAuthority(this.configuration.remoteAuthority);
 					},
 					openTunnel: async tunnelOptions => {
-						const tunnel = assertReturnsDefined(await remoteExplorerService.forward({
+						const tunnel = await remoteExplorerService.forward({
 							remote: tunnelOptions.remoteAddress,
 							local: tunnelOptions.localAddressPort,
 							name: tunnelOptions.label,
@@ -235,7 +234,11 @@ export class BrowserMain extends Disposable {
 							onAutoForward: undefined,
 							requireLocalPort: undefined,
 							protocol: tunnelOptions.protocol === TunnelProtocol.Https ? tunnelOptions.protocol : TunnelProtocol.Http
-						}));
+						});
+
+						if (tunnel === undefined) {
+							throw new ErrorNoTelemetry(`Could not open tunnel to ${tunnelOptions.remoteAddress.host}:${tunnelOptions.remoteAddress.port}.`);
+						}
 
 						if (typeof tunnel === 'string') {
 							throw new Error(tunnel);
```

### Issue A

```text
[Error] unhandlederror-Assertion Failed: Argument is `undefined` or `null`.

## Error Message
`

## Stack Trace
> ⚠️ **Stack not deminified** — no frames could be mapped to original source. The frames below are minified; line/column numbers refer to the bundled JavaScript, not the original TypeScript source. To deminify, either re-run the `create_issue` MCP tool with the VS Code build commit hash (and, for extension errors, the extension id + version), or call the standalone `deminify_stack` MCP tool.

`

## Details
| Property | Value |
| --- | --- |
| Bucket ID | [`1b430ce6-f8b4-ff78-4828-177926551aca`](https://errors.code.visualstudio.com/bucket/1b430ce6-f8b4-ff78-4828-177926551aca?product=VSCode&extension=core&commit=6928394f91b684055b873eecb8bc281365131f1c) |
| Version | 1.124.2 |
| Commit | [`6928394f`](https://insiders.vscode.dev/github/microsoft/vscode/tree/6928394f91b684055b873eecb8bc281365131f1c) |
| Last Seen | Mon Jun 15 2026 23:56:33 GMT+0000 (Coordinated Universal Time) |
| Platforms | Linux, Windows, Mac, Web |
| Product | VSCode |

---
*This issue was automatically created from the VS Code Errors Dashboard*
```

---

## P37

### Issue B

```text
Copy / paste files broken in WSL window

ElectronBuildId: 14159160

- open a WSL window on a folder, e.g. the vscode repo
- in the explorer select 'ThirdPartyNotices.txt' and press CTRL + C and CTRL + V: Nothing happens
- same when using the `Copy` context menu. `Paste` does not show up
```

### Fix (pull request)

**Fix explorer paste**

```text
<!-- Thank you for submitting a Pull Request. Please:
* Read our Pull Request guidelines:
  https://github.com/microsoft/vscode/wiki/How-to-Contribute#pull-requests
* Associate an issue with the Pull Request.
* Ensure that the code is up-to-date with the `main` branch.
* Include a description of the proposed changes and how to test them.
-->
Fix #[ref]
```

`src/vs/workbench/contrib/files/browser/fileActions.ts` (modified, +1/-1)

```diff
@@ -1132,7 +1132,7 @@ export const pasteFileHandler = async (accessor: ServicesAccessor, fileList?: Fi
 	const hostService = accessor.get(IHostService);
 
 	const context = explorerService.getContext(false);
-	const hasNativeFilesToPaste = fileList && fileList.length > 0;
+	const hasNativeFilesToPaste = fileList !== undefined && fileList.length > 0;
 	const confirmPasteNative = hasNativeFilesToPaste && configurationService.getValue<boolean>('explorer.confirmPasteNative');
 
 	const toPaste = await getFilesToPaste(fileList, clipboardService, hostService);
```

`src/vs/workbench/contrib/files/browser/views/explorerView.ts` (modified, +4/-1)

```diff
@@ -333,12 +333,15 @@ export class ExplorerView extends ViewPane implements IExplorerView {
 			}
 		}));
 
-		// Support for paste of files into explorer
+		// Native file paste: only handle when clipboardService has no resources (avoids double-paste from keybinding path)
 		this._register(DOM.addDisposableListener(DOM.getWindow(this.container), DOM.EventType.PASTE, async event => {
 			if (!this.hasFocus() || this.readonlyContext.get()) {
 				return;
 			}
 			if (event.clipboardData?.files?.length) {
+				if (await this.clipboardService.hasResources()) {
+					return;
+				}
 				await this.commandService.executeCommand('filesExplorer.paste', event.clipboardData?.files);
 			}
 		}));
```

### Issue A

```text
Copy/Paste files broken

Testing #[ref]

ElectronBuildId: 14159160

- open the VS Code repo in a VS Code window
- in the file explorer select `ThirdPartyNotices.txt`, `CTRL - c` to copy the file
- now` CTRL + v`, A dialog asks if I am sure. This is new, I don't remember we ever asked

Note in the screenshot that the file has already been copied.
`Cancel` does not delete the copied file

- select a binary file, e.g `test\componentFixtures\.screenshots\baseline\codeEditor\CodeEditor\Light.png`
- again a confirmation dialog, but paste does not do anything
```

---

## P38

### Issue B

```text
Agents - no hover on "New Tab" action
```

### Fix (pull request)

**Agents - fix primary action hover**

```text
Fixes #[ref]
```

`src/vs/sessions/contrib/changes/browser/changesView.ts` (modified, +1/-1)

```diff
@@ -315,7 +315,7 @@ class ChangesWorkbenchButtonBarWidget extends Disposable implements IChangesButt
 					: op.status === SessionChangesetOperationStatus.Running
 						? `$(loading) ${op.label}`
 						: op.label,
-				tooltip: op.description,
+				tooltip: op.description ?? op.label,
 				enabled: op.status !== SessionChangesetOperationStatus.Disabled && op.status !== SessionChangesetOperationStatus.Running,
 				run: () => changeset.invokeOperation(op.id),
 			});
```

### Issue A

```text
Agents - primary action tooltip contains icon code
```

---

## P39

### Issue B

```text
In a multiroot workspace, Copilot AH keeps asking for permission to edit files in one of the folders

1. I created an untitled multiroot workspace
2. I asked Copilot to do something, and now it keeps asking for permission to edit files in the workspace. 

Logs sent offline.
```

### Fix (pull request)

**chat: fix tool call confirmation message rendering**

```text
- Render file widget links in confirmation messages so markdown links
  in tool invocation text display as clickable file pills instead of
  plain markdown. Fixes 'Editing [file]' collapsing to just 'Editing'.
- Remove toolInput from read file confirmations to prevent the generic
  JSON input panel from being shown during permission requests.
- Update read permission display to use the view-tool invocation message
  format (e.g. 'Reading [file.json]' instead of plain text) and correct
  the confirmation title localization.

Fixes #[ref]
```

`src/vs/platform/agentHost/node/copilot/copilotToolDisplay.ts` (modified, +3/-4)

```diff
@@ -424,7 +424,7 @@ function truncate(text: string, maxLength: number): string {
  */
 function formatPathAsMarkdownLink(path: string): string {
 	const uri = URI.file(path);
-	return `[${basename(uri)}](${uri})`;
+	return `[${escapeMarkdownLinkLabel(basename(uri))}](${uri})`;
 }
 
 function formatUrlAsMarkdownLink(url: string): string {
@@ -1036,9 +1036,8 @@ export function getPermissionDisplay(request: ITypedPermissionRequest, workingDi
 		}
 		case 'read':
 			return {
-				confirmationTitle: localize('copilot.permission.read.title', "Read file?"),
-				invocationMessage: intention ?? getInvocationMessage(CopilotToolName.View, getToolDisplayName(CopilotToolName.View), path ? { path } : undefined),
-				toolInput: tryStringify(path ? { path, intention } : request) ?? undefined,
+				confirmationTitle: localize('copilot.permission.read.title', "Allow reading file outside of workspace?"),
+				invocationMessage: getInvocationMessage(CopilotToolName.View, getToolDisplayName(CopilotToolName.View), path ? { path } : undefined),
 				permissionKind: 'read',
 				permissionPath: path,
 			};
```

`src/vs/platform/agentHost/test/node/copilotToolDisplay.test.ts` (modified, +26/-0)

```diff
@@ -164,6 +164,32 @@ suite('getPermissionDisplay — cd-prefix stripping', () => {
 		const display = getPermissionDisplay(request, wd);
 		assert.strictEqual(display.toolInput, 'dir');
 	});
+
+});
+
+suite('getPermissionDisplay — read permission display', () => {
+
+	ensureNoDisposablesAreLeakedInTestSuite();
+
+	test('uses the view-tool invocation message for read permissions', () => {
+		const display = getPermissionDisplay({
+			kind: 'read',
+			path: '/Users/connor/Downloads/context7-copilot-debug-main.json',
+			intention: 'Read file: /Users/connor/Downloads/context7-copilot-debug-main.json',
+		} as ITypedPermissionRequest, URI.file('/repo/project'));
+
+		assert.deepStrictEqual({
+			invocationMessage: display.invocationMessage,
+			toolInput: display.toolInput,
+			permissionKind: display.permissionKind,
+			permissionPath: display.permissionPath,
+		}, {
+			invocationMessage: { markdown: 'Reading [context7-copilot-debug-main.json](file:///Users/connor/Downloads/context7-copilot-debug-main.json)' },
+			toolInput: undefined,
+			permissionKind: 'read',
+			permissionPath: '/Users/connor/Downloads/context7-copilot-debug-main.json',
+		});
+	});
 });
 
 suite('view tool — view_range display', () => {
```

`src/vs/platform/extensions/common/extensionsApiProposals.ts` (modified, +1/-1)

```diff
@@ -532,5 +532,5 @@ const _allApiProposals = {
 		proposal: 'https://raw.githubusercontent.com/microsoft/vscode/main/src/vscode-dts/vscode.proposed.workspaceTrust.d.ts',
 	}
 };
-export const allApiProposals = Object.freeze<{ [proposalName: string]: Readonly<{ proposal: string; version?: number }> }>(_allApiProposals);
+export const allApiProposals = Object.freeze<{ [proposalName: string]: Readonly<{ proposal: string }> }>(_allApiProposals);
 export type ApiProposalName = keyof typeof _allApiProposals;
```

`src/vs/workbench/contrib/chat/browser/widget/chatContentParts/toolInvocationParts/chatModifiedFilesConfirmationSubPart.ts` (modified, +4/-0)

```diff
@@ -25,6 +25,8 @@ import { IChatCodeBlockInfo, IChatWidgetService } from '../../../chat.js';
 import { IChatToolRiskAssessmentService } from '../../../tools/chatToolRiskAssessmentService.js';
 import { IChatContentPartRenderContext } from '../chatContentParts.js';
 import { ChatCustomConfirmationWidget, IChatConfirmationButton } from '../chatConfirmationWidget.js';
+import { renderFileWidgets } from '../chatInlineAnchorWidget.js';
+import { IChatMarkdownAnchorService } from '../chatMarkdownAnchorService.js';
 import { CollapsibleListPool, IChatCollapsibleListItem } from '../chatReferencesContentPart.js';
 import { IEditorService } from '../../../../../../services/editor/common/editorService.js';
 import { AbstractToolConfirmationSubPart } from './abstractToolConfirmationSubPart.js';
@@ -43,6 +45,7 @@ export class ChatModifiedFilesConfirmationSubPart extends AbstractToolConfirmati
 		@IChatWidgetService chatWidgetService: IChatWidgetService,
 		@ILanguageModelToolsService languageModelToolsService: ILanguageModelToolsService,
 		@IMarkdownRendererService private readonly markdownRendererService: IMarkdownRendererService,
+		@IChatMarkdownAnchorService private readonly chatMarkdownAnchorService: IChatMarkdownAnchorService,
 		@IEditorService private readonly editorService: IEditorService,
 		@ICommandService private readonly commandService: ICommandService,
 		@IChatToolRiskAssessmentService riskAssessmentService: IChatToolRiskAssessmentService,
@@ -106,6 +109,7 @@ export class ChatModifiedFilesConfirmationSubPart extends AbstractToolConfirmati
 
 		if (message) {
 			const renderedMessage = this._register(this.markdownRendererService.render(typeof message === 'string' ? new MarkdownString(message) : message));
+			renderFileWidgets(renderedMessage.element, this.instantiationService, this.chatMarkdownAnchorService, this._store);
 			container.append(renderedMessage.element);
 		}
```

### Issue A

```text
Agent asking for permission to write .tsx file within the WS

I asked for a small change to the file within the workspace, from the editor window that has that workspace open.

also 

- there is no general dropdown to change permission to bypass/autopilot
- the dropdown on "allow" in the permission widget does not open
```

---

## P40

### Issue B

```text
In progress animation sometimes doesn't show in sessions list

Sometimes I don't see a in progress animation when the session is running.

If I look at the dom element I see that `monaco-pixel-spinner-paused` is set even though it should not be:
```

### Fix (commit)

**fix #[ref]**

```text
fix #[ref]
```

`src/vs/sessions/SESSIONS_LIST.md` (modified, +1/-1)

```diff
@@ -37,7 +37,7 @@ Each session row displays:
 
 Quick-chat rows (`.session-item.quick-chat`, driven by the reactive `ISession.isQuickChat` observable) are single-line entries: the details (second) row is hidden entirely and its content is never built — smaller icon, one line of title only, tighter row height (see `SessionsTreeDelegate.ITEM_HEIGHT_QUICK_CHAT`). Regular sessions keep the standard two-line row (title + details row).
 
-Continuous row animations preserve their existing appearance while limiting rendering work: the title shimmer follows the same three-second path with at most 60 visual updates per second, and both it and the shared pixel spinner pause outside the viewport and whenever their document is hidden.
+Continuous row animations preserve their existing appearance while limiting rendering work: the title shimmer follows the same three-second path with at most 60 visual updates per second, and both it and the shared pixel spinner pause outside the viewport and whenever their document is hidden. Status icons cross-fade only for state changes within the same session; when virtualization rebinds a row template to another session, the new icon renders immediately so stale status is never shown.
 
 `SessionsFlatList` reuses the same session row renderer for sectionless surfaces, including the approval row and dynamic row height updates. Consumers that size their own container listen for content-height changes and relayout the list. When embedded inside another hover, consumers disable row hovers so moving over the list does not replace the parent hover.
```

`src/vs/sessions/browser/sessionStatusIcon.ts` (modified, +13/-5)

```diff
@@ -7,6 +7,7 @@ import * as DOM from '../../base/browser/dom.js';
 import { disposableTimeout } from '../../base/common/async.js';
 import { Disposable, DisposableMap, DisposableStore, IDisposable } from '../../base/common/lifecycle.js';
 import { ThemeIcon } from '../../base/common/themables.js';
+import { URI } from '../../base/common/uri.js';
 import { createPixelSpinner } from '../../base/browser/ui/pixelSpinner/pixelSpinner.js';
 import { asCssVariable } from '../../platform/theme/common/colorUtils.js';
 import { IAccessibilityService } from '../../platform/accessibility/common/accessibility.js';
@@ -49,13 +50,13 @@ interface ISessionStatusInputs {
  * - cross-fades between glyphs/variants,
  * - re-renders automatically when the reduced-motion preference changes.
  *
- * Call {@link setStatus} on every status/read/archive change, and {@link reset}
- * to snap (no cross-fade) the next render — e.g. when the host is rebound to a
- * different session.
+ * Call {@link setStatus} on every status/read/archive change. Reusable hosts pass
+ * the session resource so rebinding snaps instead of cross-fading stale content.
  */
 export class SessionStatusIcon extends Disposable {
 
 	private _currentCacheKey: string | undefined;
+	private _currentSessionResource: string | undefined;
 	private _lastInputs: ISessionStatusInputs | undefined;
 
 	/** Owns the removal timers for outgoing icons mid cross-fade. */
@@ -83,9 +84,15 @@ export class SessionStatusIcon extends Disposable {
 
 	/**
 	 * Updates the rendered status. Cross-fades when the glyph/variant changes
-	 * (after the first render); identical re-renders only refresh the color.
+	 * within one session; a different session resource snaps to the new icon.
 	 */
-	setStatus(status: SessionStatus, isRead: boolean, isArchived: boolean, completedStateIcon?: ThemeIcon): void {
+	setStatus(status: SessionStatus, isRead: boolean, isArchived: boolean, completedStateIcon?: ThemeIcon, sessionResource?: URI): void {
+		const sessionResourceKey = sessionResource?.toString();
+		if (sessionResourceKey !== undefined && sessionResourceKey !== this._currentSessionResource) {
+			this.reset();
+			this._currentSessionResource = sessionResourceKey;
+		}
+
 		const inputs: ISessionStatusInputs = { status, isRead, isArchived, completedStateIcon };
 		this._lastInputs = inputs;
 		this._render(inputs);
@@ -97,6 +104,7 @@ export class SessionStatusIcon extends Disposable {
 	 */
 	reset(): void {
 		this._currentCacheKey = undefined;
+		this._currentSessionResource = undefined;
 		this._lastInputs = undefined;
 		this._swapStore.clear();
 		this._iconDisposables.clearAndDisposeAll();
```

`src/vs/sessions/contrib/sessions/browser/views/sessionsList.ts` (modified, +2/-4)

```diff
@@ -552,10 +552,8 @@ class SessionItemRenderer implements ITreeRenderer<SessionListItem, FuzzyScore,
 			const isQuickChat = element.isQuickChat?.read(reader) ?? false;
 			const completedStateIcon = gitHubInfo?.pullRequest?.icon;
 
-			// The status icon (spinner vs. codicon, cross-fade, reduced-motion) is fully
-			// owned by the SessionStatusIcon widget; here we just feed it the latest state.
-			// Row recycling re-feeds the widget, which cross-fades to the new session's icon.
-			template.statusIcon.setStatus(sessionStatus, isRead, isArchived, completedStateIcon);
+			// The status icon widget snaps on row recycling and cross-fades real state changes.
+			template.statusIcon.setStatus(sessionStatus, isRead, isArchived, completedStateIcon, element.resource);
 			// The title shimmer (toggled by the `in-progress` class) is phase-aligned
 			// across rows via an `animationstart` handler on the title element, so no
 			// per-state work is needed here.
```

`src/vs/sessions/test/browser/sessionStatusIcon.test.ts` (added, +86/-0)

```diff
@@ -0,0 +1,86 @@
+/*---------------------------------------------------------------------------------------------
+ *  Copyright (c) Microsoft Corporation. All rights reserved.
+ *  Licensed under the MIT License. See License.txt in the project root for license information.
+ *--------------------------------------------------------------------------------------------*/
+
+import assert from 'assert';
+import { Codicon } from '../../../base/common/codicons.js';
+import { URI } from '../../../base/common/uri.js';
+import { mock } from '../../../base/test/common/mock.js';
+import { ensureNoDisposablesAreLeakedInTestSuite } from '../../../base/test/common/utils.js';
+import { TestAccessibilityService } from '../../../platform/accessibility/test/common/testAccessibilityService.js';
+import { SessionStatusIcon } from '../../browser/sessionStatusIcon.js';
+import { ISessionsListModelService } from '../../services/sessions/browser/sessionsListModelService.js';
+import { SessionStatus } from '../../services/sessions/common/session.js';
+
+interface IRenderedIcon {
+	readonly className: string;
+	readonly fadingOut: string | undefined;
+	readonly opacity: string;
+	readonly transition: string;
+}
+
+function getRenderedIcons(container: HTMLElement): IRenderedIcon[] {
+	return Array.from(container.children, child => {
+		if (!(child instanceof HTMLElement)) {
+			throw new Error('Expected an HTML status icon');
+		}
+		return {
+			className: child.className,
+			fadingOut: child.dataset.iconFadingOut,
+			opacity: child.style.opacity,
+			transition: child.style.transition,
+		};
+	});
+}
+
+suite('Sessions - SessionStatusIcon', () => {
+	const store = ensureNoDisposablesAreLeakedInTestSuite();
+
+	test('snaps on session rebind and cross-fades same-session status changes', () => {
+		const container = document.createElement('div');
+		const modelService = new class extends mock<ISessionsListModelService>() {
+			override getStatusIcon(status: SessionStatus) {
+				return status === SessionStatus.Error ? Codicon.error : Codicon.check;
+			}
+		}();
+		const icon = store.add(new SessionStatusIcon(container, new TestAccessibilityService(), modelService));
+		const firstSession = URI.parse('session:first');
+		const secondSession = URI.parse('session:second');
+
+		icon.setStatus(SessionStatus.Completed, true, false, undefined, firstSession);
+		const initial = getRenderedIcons(container);
+
+		icon.setStatus(SessionStatus.Error, true, false, undefined, secondSession);
+		const rebound = getRenderedIcons(container);
+
+		icon.setStatus(SessionStatus.Completed, true, false, undefined, secondSession);
+		const transitioned = getRenderedIcons(container);
+
+		assert.deepStrictEqual({ initial, rebound, transitioned }, {
+			initial: [{
+				className: 'codicon codicon-check',
+				fadingOut: undefined,
+				opacity: '',
+				transition: '',
+			}],
+			rebound: [{
+				className: 'codicon codicon-error',
+				fadingOut: undefined,
+				opacity: '',
+				transition: '',
+			}],
+			transitioned: [{
+				className: 'codicon codicon-error',
+				fadingOut: '1',
+				opacity: '',
+				transition: 'opacity 180ms',
+			}, {
+				className: 'codicon codicon-check',
+				fadingOut: undefined,
+				opacity: '0',
+				transition: 'opacity 180ms',
+			}],
+		});
+	});
+});
```

### Issue A

```text
Random animated icons when scrolling list

- Scroll session rows in and out of view
- As they are rerendered, the icon render is delayed and animated unnecessarily

I suspect that we have an animaiton on the icon which is intended for state transitions on one session, but it kicks in on every render of items in the virtualized list. So you see the icon that was previously used on the row template. I don't know who might have been involved with this

https://github.com/user-attachments/assets/552695d6-b0e3-4cec-a274-faadf777d311
```

---

## P41

### Issue B

```text
Cannot rename when copilot limit reached its limit

I cant use renaming capabilities because right after rename action, when the rename popup shows up, it closes and dialog "GitHub Copilot Quota Reached" pops up.

It should ignore using Copilot in rename action if Copilot cannot be used
```

### Fix (pull request)

**copilot: don't show quota dialog for automatic rename suggestions**

```text
Fixes #[ref]

## Problem

When the user presses **F2** to rename a symbol, the rename widget automatically requests AI rename suggestions from Copilot in the background (`triggerKind = Automatic`). If the user has hit their Copilot quota, the provider invokes a modal *Quota Exceeded* dialog (`workbench.action.chat.openQuotaExceededDialog`).

That modal steals focus from the rename widget, which then  leaving the user unable to rename a variable at all. Dismissing the dialog and pressing F2 again just reopens the dialog.cancels 

This matches the workaround discovered by users in the issue: disabling `github.copilot.renameSuggestions.triggerAutomatically` skips the AI fetch entirely so the dialog never appears.

## Fix

Gate the quota-exceeded dialog on `triggerKind === NewSymbolNameTriggerKind.Invoke`, so it only shows when the user **explicitly** asked for AI rename suggestions. For automatic background triggers fired by the rename widget, the provider now fails silently (returning `null`) and lets the rename widget proceed normally.

This is consistent with the broader principle that automatic background AI features must not disrupt the user's primary editing flow.
```

`extensions/copilot/src/extension/renameSuggestions/node/renameSuggestionsProvider.ts` (modified, +19/-2)

```diff
@@ -155,7 +155,10 @@ export class RenameSuggestionsProvider implements vscode.NewSymbolNamesProvider
 						);
 						const fetchTime = sw.elapsed();
 
-						if (fetchResult.type === ChatFetchResponseType.QuotaExceeded || (fetchResult.type === ChatFetchResponseType.RateLimited && this._authService.copilotToken?.isNoAuthUser)) {
+						// @ulugbekna: only show the quota exceeded dialog when the user manually invoked rename suggestions.
+						// For automatic triggers (e.g., when pressing F2), showing a modal dialog steals focus from the
+						// rename widget and cancels the user's rename action - see #[ref]
+						if (RenameSuggestionsProvider.shouldShowQuotaExceededDialog(triggerKind, fetchResult.type, this._authService.copilotToken?.isNoAuthUser ?? false)) {
 							await this._notificationService.showQuotaExceededDialog({ isNoAuthUser: this._authService.copilotToken?.isNoAuthUser ?? false });
 						}
 
@@ -288,8 +291,22 @@ export class RenameSuggestionsProvider implements vscode.NewSymbolNamesProvider
 		return newSymbolNames.map(newSymbolName => enforceNamingConvention(newSymbolName, targetNamingConvention));
 	}
 
-	public static parseResponse(reply: string): { replyFormat: ReplyFormat; redundantCharCount: number; symbolNames: string[] } {
+	/**
+	 * Determines whether to show the quota exceeded dialog for a rename suggestions fetch result.
+	 *
+	 * The dialog is only shown for manually-invoked rename suggestions ({@link NewSymbolNameTriggerKind.Invoke}).
+	 * For automatic triggers (e.g., when pressing F2), showing a modal dialog steals focus from the rename
+	 * widget and cancels the user's rename action - see #[ref]
+	 */
+	public static shouldShowQuotaExceededDialog(triggerKind: NewSymbolNameTriggerKind, fetchResultType: ChatFetchResponseType, isNoAuthUser: boolean): boolean {
+		if (triggerKind !== NewSymbolNameTriggerKind.Invoke) {
+			return false;
+		}
+		return fetchResultType === ChatFetchResponseType.QuotaExceeded
+			|| (fetchResultType === ChatFetchResponseType.RateLimited && isNoAuthUser);
+	}
 
+	public static parseResponse(reply: string): { replyFormat: ReplyFormat; redundantCharCount: number; symbolNames: string[] } {
 		const parsedAsJSONStringArray = RenameSuggestionsProvider._parseReplyAsJSONStringArray(reply);
 		if (parsedAsJSONStringArray !== undefined) {
 			return parsedAsJSONStringArray;
```

`extensions/copilot/src/extension/renameSuggestions/test/node/renameSuggestionsProvider.spec.tsx` (modified, +29/-0)

```diff
@@ -5,6 +5,8 @@
 
 import { outdent } from 'outdent';
 import { expect, suite, test } from 'vitest';
+import { ChatFetchResponseType } from '../../../../platform/chat/common/commonTypes';
+import { NewSymbolNameTriggerKind } from '../../../../vscodeTypes';
 import { RenameSuggestionsProvider } from '../../node/renameSuggestionsProvider';
 
 suite('processReply', () => {
@@ -259,3 +261,30 @@ suite('preprocessSymbolNames', () => {
 		expect(result).toEqual(['camelCase', 'snake_case', 'PascalCase', 'UPPER_SNAKE_CASE', 'lower-kebab-case']);
 	});
 });
+
+suite('shouldShowQuotaExceededDialog', () => {
+	test('shows for manual invoke + quota exceeded', () => {
+		expect(RenameSuggestionsProvider.shouldShowQuotaExceededDialog(NewSymbolNameTriggerKind.Invoke, ChatFetchResponseType.QuotaExceeded, false)).toBe(true);
+	});
+
+	test('shows for manual invoke + rate limited + no-auth user', () => {
+		expect(RenameSuggestionsProvider.shouldShowQuotaExceededDialog(NewSymbolNameTriggerKind.Invoke, ChatFetchResponseType.RateLimited, true)).toBe(true);
+	});
+
+	test('does not show for manual invoke + rate limited + signed-in user', () => {
+		expect(RenameSuggestionsProvider.shouldShowQuotaExceededDialog(NewSymbolNameTriggerKind.Invoke, ChatFetchResponseType.RateLimited, false)).toBe(false);
+	});
+
+	test('does not show for manual invoke + success', () => {
+		expect(RenameSuggestionsProvider.shouldShowQuotaExceededDialog(NewSymbolNameTriggerKind.Invoke, ChatFetchResponseType.Success, false)).toBe(false);
+	});
+
+	// Regression test for #[ref]
+	test('does not show for automatic trigger + quota exceeded', () => {
+		expect(RenameSuggestionsProvider.shouldShowQuotaExceededDialog(NewSymbolNameTriggerKind.Automatic, ChatFetchResponseType.QuotaExceeded, false)).toBe(false);
+	});
+
+	test('does not show for automatic trigger + rate limited + no-auth user', () => {
+		expect(RenameSuggestionsProvider.shouldShowQuotaExceededDialog(NewSymbolNameTriggerKind.Automatic, ChatFetchResponseType.RateLimited, true)).toBe(false);
+	});
+});
```

### Issue A

```text
VSCode won't let me rename a variable

1. Press F2 to rename a variable.

# Expected Result

I can rename a variable.

# Actual Result

A pop-up shows up, and the renaming action gets canceled.
```

---

## P42

### Issue B

```text
Agents Window: Unable to continue archived session due to deleted worktree

### Description

Tried to continue an archived session because I realized it had good context I could reuse for a related task, but ran into this error that wouldn't let me continue the session since the worktree had already been deleted. Forking didn't work either. Would be cool if there was a way out of this. See screenshot below.

### Issue Details

Item|Value
---|---
Issue Category|Bug
Target|Agents Window
VS Code Version|Code - Insiders 1.128.0-insider (2be9624b801009a53db8f629bd7762137d100007, 2026-07-02T16:57:42Z)
OS Version|Darwin arm64 25.5.0

### Attachments
```

### Fix (pull request)

**Avoid offering worktree isolation for folders with no commits**

```text
Fixes #[ref]
```

`src/vs/platform/agentHost/node/copilot/copilotAgent.ts` (modified, +6/-0)

```diff
@@ -2381,6 +2381,12 @@ export class CopilotAgent extends Disposable implements IAgent {
 			return undefined;
 		}
 
+		// Skip worktree isolation for a repo with no commits yet (unborn HEAD); `git worktree add` would fail.
+		const headCommit = await this._gitService.revParse(repositoryRoot, 'HEAD').catch(() => undefined);
+		if (!headCommit) {
+			return undefined;
+		}
+
 		const currentBranch = await this._gitService.getCurrentBranch(repositoryRoot) ?? 'HEAD';
 		const defaultBranch = await this._gitService.getDefaultBranch(repositoryRoot) ?? currentBranch;
 		return { currentBranch, defaultBranch };
```

`src/vs/platform/agentHost/test/node/copilotAgent.test.ts` (modified, +38/-1)

```diff
@@ -39,6 +39,7 @@ import { ActionType, type ChatAction, type IDeltaAction, type SessionAction } fr
 import { AgentConfigurationService, IAgentConfigurationService } from '../../node/agentConfigurationService.js';
 import { AgentHostStateManager } from '../../node/agentHostStateManager.js';
 import { IAgentHostGitService } from '../../common/agentHostGitService.js';
+import { SessionConfigKey } from '../../common/sessionConfigKeys.js';
 import { IAgentHostTerminalManager } from '../../node/agentHostTerminalManager.js';
 import { IAgentHostOTelService } from '../../common/otel/agentHostOTelService.js';
 import { AgentHostCompletions, IAgentHostCompletions } from '../../node/agentHostCompletions.js';
@@ -67,6 +68,7 @@ class TestAgentHostGitService implements IAgentHostGitService {
 	declare readonly _serviceBrand: undefined;
 
 	repositoryRoot: URI | undefined = undefined;
+	headCommit: string | undefined = '0'.repeat(40);
 	addedWorktrees: { repositoryRoot: URI; worktree: URI; branchName: string; startPoint: string }[] = [];
 	addedExistingWorktrees: { repositoryRoot: URI; worktree: URI; branchName: string }[] = [];
 	removedWorktrees: { repositoryRoot: URI; worktree: URI }[] = [];
@@ -106,7 +108,9 @@ class TestAgentHostGitService implements IAgentHostGitService {
 	async commitTree(): Promise<undefined> { return undefined; }
 	async updateRef(): Promise<void> { }
 	async deleteRefs(): Promise<void> { }
-	async revParse(): Promise<undefined> { return undefined; }
+	async revParse(_repositoryRoot: URI, expression: string): Promise<string | undefined> {
+		return expression === 'HEAD' ? this.headCommit : undefined;
+	}
 	async computeFileDiffsBetweenRefs(): Promise<undefined> { return undefined; }
 }
 
@@ -2831,6 +2835,39 @@ suite('CopilotAgent', () => {
 			}
 		});
 
+		test('resolveSessionConfig does not offer or default to worktree isolation when the repository has no commits', async () => {
+			const repositoryRoot = URI.joinPath(URI.file(tmpDir), 'empty-repo-config');
+			await fs.mkdir(repositoryRoot.fsPath, { recursive: true });
+
+			const gitService = new TestAgentHostGitService();
+			gitService.repositoryRoot = repositoryRoot;
+
+			const agent = createTestAgent(disposables, {
+				sessionDataService: disposables.add(new TestSessionDataService()),
+				copilotClient: new TestCopilotClient([]),
+				gitService,
+			}) as TestableCopilotAgent;
+
+			try {
+				await agent.authenticate('https://api.github.com', 'token');
+
+				// Repository with commits: worktree is offered and is the default.
+				gitService.headCommit = '0'.repeat(40);
+				const withCommits = await agent.resolveSessionConfig({ workingDirectory: repositoryRoot });
+				assert.strictEqual(withCommits.values[SessionConfigKey.Isolation], 'worktree', 'worktree should be the default isolation when the repo has commits');
+
+				// Empty repository (no commits): worktree must not be offered or
+				// defaulted — the session should run directly in the folder.
+				gitService.headCommit = undefined;
+				const noCommits = await agent.resolveSessionConfig({ workingDirectory: repositoryRoot });
+				assert.strictEqual(noCommits.values[SessionConfigKey.Isolation], 'folder', 'isolation must default to folder for a repo without commits');
+				const isolationSchema = noCommits.schema.properties?.[SessionConfigKey.Isolation] as { enum?: readonly string[] } | undefined;
+				assert.deepStrictEqual(isolationSchema?.enum, ['folder'], 'worktree must not be offered for a repo without commits');
+			} finally {
+				await disposeAgent(agent);
+			}
+		});
+
 		test('onArchivedChanged removes the worktree on archive and recreates it on unarchive', async () => {
 			const sessionId = 'archive-cleanup-session';
 			const session = AgentSession.uri('copilotcli', sessionId);
```

### Issue A

```text
Agents window + AHP: Worktree failure error

From #[ref]#issuecomment-4734066705, I'm now getting `Error: (sendFailed) Error: git worktree exited with code 128: fatal: Could not reset index file to revision 'HEAD'.` in the Agents window.
```

---

## P43

### Issue B

```text
[Unhandled Error] Uncaught TypeError: Cannot read properties of undefined (reading 'substring')

Issue created from VS Code Errors Analysis Dashboard

## Error Bucket
`b9611c44-28d9-0ca9-14b1-990bfd91489a`

## Error Message

## Stack Trace

## Details
| Property | Value |
| --- | --- |
| Version | 1.108.2 |
| Commit | [c9d77990](https://github.com/microsoft/vscode/commit/c9d77990917f3102ada88be140d28b038d1dd7c7) |
| Last Seen | 2026-01-25T23:59:24.330Z |
| Total Hits | 1.2M |
| Affected Users | 5.7K |
| Platforms | Windows, Linux |
| Product | VSCode |

---
*This issue was automatically created from the VS Code Errors Dashboard*
```

### Fix (pull request)

**Fix error in rasterizeGlyph**

```text
Fixes #[ref]

<!-- Thank you for submitting a Pull Request. Please:
* Read our Pull Request guidelines:
  https://github.com/microsoft/vscode/wiki/How-to-Contribute#pull-requests
* Associate an issue with the Pull Request.
* Ensure that the code is up-to-date with the `main` branch.
* Include a description of the proposed changes and how to test them.
-->
```

`src/vs/editor/browser/gpu/raster/glyphRasterizer.ts` (modified, +2/-2)

```diff
@@ -7,7 +7,7 @@ import { memoize } from '../../../../base/common/decorators.js';
 import { Disposable } from '../../../../base/common/lifecycle.js';
 import { isMacintosh } from '../../../../base/common/platform.js';
 import { StringBuilder } from '../../../common/core/stringBuilder.js';
-import { FontStyle, TokenMetadata } from '../../../common/encodedTokenAttributes.js';
+import { ColorId, FontStyle, TokenMetadata } from '../../../common/encodedTokenAttributes.js';
 import type { DecorationStyleCache } from '../css/decorationStyleCache.js';
 import { ensureNonNullable } from '../gpuUtils.js';
 import { type IBoundingBox, type IGlyphRasterizer, type IRasterizedGlyph } from './raster.js';
@@ -118,7 +118,7 @@ export class GlyphRasterizer extends Disposable implements IGlyphRasterizer {
 		const subPixelXOffset = (tokenMetadata & 0b1111) / 10;
 
 		const bgId = TokenMetadata.getBackground(tokenMetadata);
-		const bg = colorMap[bgId];
+		const bg = colorMap[bgId] ?? colorMap[ColorId.DefaultBackground];
 
 		const decorationStyleSet = this._decorationStyleCache.getStyleSet(decorationStyleSetId);
```

### Issue A

```text
Uncaught TypeError: Cannot read properties of undefined (reading 'substring')

[Go to Errors Site](https://errors.code.visualstudio.com/card?ch=4949701c880d4bdb949e3c0e6b400288da7f474b&bH=394affaf-499b-6100-8f1b-bdb6b4e4f04e)
```

---

## P44

### Issue B

```text
Agents window: make model provider & billing clear for 3rd-party agents (Claude / Codex)

### Summary
Offering Claude and Codex in the agent dropdown is currently ambiguous: users can't tell which model provider or subscription the harness runs against. This has been strong, recurring feedback, and I couldn't get a single user to understand the value prop and how it actually works without a lengthy explainer.

### Main blocker: Which provider/subscription is being used?
Most users assume that picking Claude runs against **their own Claude Code subscription**, and they'd love to keep using it inside our Agents UI. In reality the harness routes through the Copilot proxy and **counts against their GitHub Copilot tokens**.

**Impact:** Users don't realize this isn't their existing Claude Code subscription and instead consumes Copilot tokens — a serious trust risk once they find out.

### Model picker vs. agent picker
Developers use the same umbrella terms ("Claude", "Codex") for both **model families** and the **harness products**. The model picker and the agent picker don't differentiate their intent enough, so it's unclear what a selection actually means.

**Impact:** Users don't understand the agent picker and avoid using it.

### Prior art
The Claude tooltip in the **editor window** is a nice pattern worth building on.

### Ideas (not committed)
- Improve the labels and hover/tooltip details in the Agents window to explain the provider/subscription and billing.
- Extend the editor-window Claude tooltip to the **Codex** harness.
- Add equivalent tooltips in the **Agents window**.
- A one-off explainer the first time a user picks a 3rd-party agent.
- Make the active subscription explicit, with an easy toggle (e.g. disabling the Copilot proxy for Claude — foundation already started).

/cc @TylerLeonhardt @giuspepe
```

### Fix (pull request)

**sessions: show provider names as section headers in session type picker**

```text
Fixes #[ref]

### What

The session type picker (harness picker) showed provider names like **Copilot Chat** and **Local Agent Host** as inline descriptors to the right of the first row in each group. They read like a label on that adjacent row, making it look like there were duplicate/broken entries (e.g. two "Claude" rows).

This change renders the provider name as a proper **section header above** each group, with a divider between sections, when more than one provider contributes session types.

### Details

- Session types are grouped by their provider's display label, preserving first-seen order, so each header is shown **once** even when providers are interleaved in the folder list or share a label (dedup).
- The same grouping/header treatment is applied to the mobile bottom-sheet variant (`MobileSessionTypePicker`).
- Renames the local provider label from "Local Chat" to "Copilot Chat".

### Notes for reviewers

- Headers/dividers only render when there is more than one group; single-provider pickers are unchanged.
- Validated with `compile-check-ts-native`, `valid-layers-check`, ESLint, and the `SessionTypePicker` unit tests.
```

`src/vs/sessions/contrib/chat/browser/mobile/mobileSessionTypePicker.ts` (modified, +30/-26)

```diff
@@ -12,7 +12,7 @@ import { IChatSessionsService } from '../../../../../workbench/contrib/chat/comm
 import { ILanguageModelsService } from '../../../../../workbench/contrib/chat/common/languageModels.js';
 import { getSessionTypeAvailability, getSessionTypeUnavailableLabel, SessionTypeAvailability } from '../../../../../workbench/contrib/chat/browser/agentSessions/sessionTypeAvailability.js';
 import { IChatEntitlementService } from '../../../../../workbench/services/chat/common/chatEntitlementService.js';
-import { ISessionsManagementService } from '../../../../services/sessions/common/sessionsManagement.js';
+import { IProviderSessionType, ISessionsManagementService } from '../../../../services/sessions/common/sessionsManagement.js';
 import { ISessionsProvidersService } from '../../../../services/sessions/browser/sessionsProvidersService.js';
 import { ISession } from '../../../../services/sessions/common/session.js';
 import { IObservable } from '../../../../../base/common/observable.js';
@@ -72,34 +72,38 @@ export class MobileSessionTypePicker extends SessionTypePicker {
 		}
 
 		// Build sheet items — composite id is `providerId\u0000sessionTypeId`
-		// so we can map back to the right provider on selection. Show the
-		// provider's label as a section title only for provider groups
-		// that contain at least one duplicated session type label.
-		const labelCounts = new Map<string, number>();
-		for (const { sessionType } of this._folderSessionTypes) {
-			labelCounts.set(sessionType.label, (labelCounts.get(sessionType.label) ?? 0) + 1);
-		}
-		const providersWithDuplicates = new Set<string>();
-		for (const { providerId, sessionType } of this._folderSessionTypes) {
-			if ((labelCounts.get(sessionType.label) ?? 0) > 1) {
-				providersWithDuplicates.add(providerId);
+		// so we can map back to the right provider on selection. Group session
+		// types by their provider's display label (preserving first-seen order)
+		// so each section title is shown once even when providers are
+		// interleaved or share a label. Show titles only when more than one
+		// group exists.
+		const groups = new Map<string, IProviderSessionType[]>();
+		for (const folderType of this._folderSessionTypes) {
+			const groupTitle = this._sessionsProvidersService.getProvider(folderType.providerId)?.label ?? folderType.providerId;
+			const existing = groups.get(groupTitle);
+			if (existing) {
+				existing.push(folderType);
+			} else {
+				groups.set(groupTitle, [folderType]);
 			}
 		}
+		const showSectionHeaders = groups.size > 1;
 		const sheetItems: IMobilePickerSheetItem[] = [];
-		let lastProviderId: string | undefined;
-		for (const { providerId, sessionType } of this._folderSessionTypes) {
-			const isFirstInGroup = providerId !== lastProviderId;
-			lastProviderId = providerId;
-			const availability = getSessionTypeAvailability(this.chatSessionsService, this.chatEntitlementService, this.languageModelsService, sessionType.chatSessionType ?? sessionType.id);
-			sheetItems.push({
-				id: `${providerId}\u0000${sessionType.id}`,
-				label: sessionType.label,
-				icon: sessionType.icon,
-				checked: providerId === this._picked?.providerId && sessionType.id === this._picked?.sessionTypeId,
-				disabled: availability !== SessionTypeAvailability.Available,
-				description: getSessionTypeUnavailableLabel(availability),
-				sectionTitle: providersWithDuplicates.has(providerId) && isFirstInGroup ? (this._sessionsProvidersService.getProvider(providerId)?.label ?? providerId) : undefined,
-			});
+		for (const [groupTitle, types] of groups) {
+			let isFirstInGroup = true;
+			for (const { providerId, sessionType } of types) {
+				const availability = getSessionTypeAvailability(this.chatSessionsService, this.chatEntitlementService, this.languageModelsService, sessionType.chatSessionType ?? sessionType.id);
+				sheetItems.push({
+					id: `${providerId}\u0000${sessionType.id}`,
+					label: sessionType.label,
+					icon: sessionType.icon,
+					checked: providerId === this._picked?.providerId && sessionType.id === this._picked?.sessionTypeId,
+					disabled: availability !== SessionTypeAvailability.Available,
+					description: getSessionTypeUnavailableLabel(availability),
+					sectionTitle: showSectionHeaders && isFirstInGroup ? groupTitle : undefined,
+				});
+				isFirstInGroup = false;
+			}
 		}
 
 		const trigger = this._triggerElement;
```

`src/vs/sessions/contrib/chat/browser/sessionTypePicker.ts` (modified, +60/-43)

```diff
@@ -65,6 +65,13 @@ interface ISessionTypePickerItem {
 	readonly sessionTypeId: string;
 	readonly label: string;
 	readonly checked?: boolean;
+	/**
+	 * Provider display label, set when the picker shows section headers so the
+	 * accessibility label can disambiguate same-named types (e.g. "Claude")
+	 * across providers — headers are skipped by list navigation and aren't
+	 * announced on their own.
+	 */
+	readonly groupLabel?: string;
 }
 
 export class SessionTypePicker extends Disposable {
@@ -219,51 +226,61 @@ export class SessionTypePicker extends Disposable {
 			return;
 		}
 
-		// Determine which providers contain at least one duplicated label.
-		// Only those providers need a group title for disambiguation.
-		const labelCounts = new Map<string, number>();
-		for (const { sessionType } of folderTypes) {
-			labelCounts.set(sessionType.label, (labelCounts.get(sessionType.label) ?? 0) + 1);
-		}
-		const providersWithDuplicates = new Set<string>();
-		for (const { providerId, sessionType } of folderTypes) {
-			if ((labelCounts.get(sessionType.label) ?? 0) > 1) {
-				providersWithDuplicates.add(providerId);
+		// Group session types by their provider's display label, preserving
+		// first-seen order. Providers can be interleaved in the folder list and
+		// distinct providers can share a label, so collecting by label avoids
+		// rendering the same section header more than once.
+		const groups = new Map<string, IProviderSessionType[]>();
+		for (const folderType of folderTypes) {
+			const provider = this.sessionsProvidersService.getProvider(folderType.providerId);
+			const groupTitle = provider?.label ?? folderType.providerId;
+			const existing = groups.get(groupTitle);
+			if (existing) {
+				existing.push(folderType);
+			} else {
+				groups.set(groupTitle, [folderType]);
 			}
 		}
-		const hasDuplicateLabels = providersWithDuplicates.size > 0;
+		const showSectionHeaders = groups.size > 1;
 
-		const providersService = this.sessionsProvidersService;
 		const groupedItems: IActionListItem<ISessionTypePickerItem>[] = [];
-		let lastProviderId: string | undefined;
-		for (const { providerId, sessionType } of folderTypes) {
-			const provider = providersService.getProvider(providerId);
-			const groupTitle = provider?.label ?? providerId;
-			const isFirstInGroup = providerId !== lastProviderId;
-			lastProviderId = providerId;
-			const isCurrent = this._picked?.providerId === providerId && this._picked?.sessionTypeId === sessionType.id;
-			const availability = getSessionTypeAvailability(this.chatSessionsService, this.chatEntitlementService, this.languageModelsService, sessionType.chatSessionType ?? sessionType.id);
-			const unavailable = availability !== SessionTypeAvailability.Available;
-			const item: ISessionTypePickerItem = isCurrent
-				? { providerId, sessionTypeId: sessionType.id, label: sessionType.label, checked: true }
-				: { providerId, sessionTypeId: sessionType.id, label: sessionType.label };
-			groupedItems.push({
-				kind: ActionListItemKind.Action,
-				label: sessionType.label,
-				disabled: unavailable,
-				...(unavailable ? {
-					description: getSessionTypeUnavailableDescription(availability),
-					hover: { content: getSessionTypeUnavailableHover(availability) },
-				} : {}),
-				group: providersWithDuplicates.has(providerId) ? {
-					title: isFirstInGroup ? groupTitle : '',
-					icon: sessionType.icon,
-				} : {
-					title: '',
-					icon: sessionType.icon,
-				},
-				item,
-			});
+		for (const [groupTitle, types] of groups) {
+			if (showSectionHeaders) {
+				if (groupedItems.length > 0) {
+					groupedItems.push({ kind: ActionListItemKind.Separator, label: '' });
+				}
+				groupedItems.push({
+					kind: ActionListItemKind.Header,
+					group: { title: groupTitle },
+					label: groupTitle,
+				});
+			}
+			for (const { providerId, sessionType } of types) {
+				const isCurrent = this._picked?.providerId === providerId && this._picked?.sessionTypeId === sessionType.id;
+				const availability = getSessionTypeAvailability(this.chatSessionsService, this.chatEntitlementService, this.languageModelsService, sessionType.chatSessionType ?? sessionType.id);
+				const unavailable = availability !== SessionTypeAvailability.Available;
+				const item: ISessionTypePickerItem = {
+					providerId,
+					sessionTypeId: sessionType.id,
+					label: sessionType.label,
+					...(isCurrent ? { checked: true } : {}),
+					...(showSectionHeaders ? { groupLabel: groupTitle } : {}),
+				};
+				groupedItems.push({
+					kind: ActionListItemKind.Action,
+					label: sessionType.label,
+					disabled: unavailable,
+					...(unavailable ? {
+						description: getSessionTypeUnavailableDescription(availability),
+						hover: { content: getSessionTypeUnavailableHover(availability) },
+					} : {}),
+					group: {
+						title: '',
+						icon: sessionType.icon,
+					},
+					item,
+				});
+			}
 		}
 
 		const triggerElement = this._triggerElement;
@@ -284,10 +301,10 @@ export class SessionTypePicker extends Disposable {
 			undefined,
 			[],
 			{
-				getAriaLabel: (item) => item.label ?? '',
+				getAriaLabel: (element) => element.item?.groupLabel ? localize('sessionTypePicker.itemAriaLabel', "{0}, {1}", element.label ?? '', element.item.groupLabel) : (element.label ?? ''),
 				getWidgetAriaLabel: () => localize('sessionTypePicker.ariaLabel', "Session Type"),
 			},
-			{ showGroupTitleOnFirstItem: hasDuplicateLabels },
+			{ minWidth: 200 },
 		);
 	}
```

`src/vs/sessions/contrib/providers/localChatSessions/browser/localChatSessionsProvider.ts` (modified, +1/-1)

```diff
@@ -395,7 +395,7 @@ class LocalSession extends Disposable {
 export class LocalChatSessionsProvider extends Disposable implements ISessionsProvider {
 
 	readonly id = LOCAL_PROVIDER_ID;
-	readonly label = localize('localChatSessionsProvider', "Local Chat");
+	readonly label = localize('localChatSessionsProvider', "Copilot Chat");
 	readonly icon = Codicon.vm;
 	readonly order = 0;
 	readonly browseActions: readonly [] = [];
```

`test/automation/src/agentsWindow.ts` (modified, +17/-2)

```diff
@@ -121,11 +121,26 @@ export class AgentsWindow {
 		}
 
 		const items = await this.code.waitForElements(itemSel, /* recursive */ true);
-		const matchIndex = items.findIndex(el => (el.textContent ?? '').trim().toLowerCase().includes(needle));
+		const isActionRow = (el: { className: string }) => el.className.includes('action');
+		const rowText = (el: { textContent: string }) => (el.textContent ?? '').trim().toLowerCase();
+
+		// Prefer an actionable row whose label matches directly (e.g. a
+		// session type label like "Claude" or "Copilot CLI").
+		let matchIndex = items.findIndex(el => isActionRow(el) && rowText(el).includes(needle));
+		// Otherwise treat the label as a provider section header (e.g. "Local
+		// Agent Host"): headers are non-clickable rows rendered above their
+		// session types, so select the first actionable row beneath the header.
+		if (matchIndex < 0) {
+			const headerIndex = items.findIndex(el => !isActionRow(el) && rowText(el).includes(needle));
+			if (headerIndex >= 0) {
+				matchIndex = items.findIndex((el, index) => index > headerIndex && isActionRow(el));
+			}
+		}
 		if (matchIndex < 0) {
 			throw new Error(`Session type "${label}" not found in picker. Available: ${items.map(i => (i.textContent ?? '').trim()).join(', ')}`);
 		}
-		await this.code.waitAndClick(`.action-widget .monaco-list-row[data-index="${matchIndex}"]`);
+		const dataIndex = items[matchIndex].attributes['data-index'] ?? String(matchIndex);
+		await this.code.waitAndClick(`.action-widget .monaco-list-row[data-index="${dataIndex}"]`);
 	}
 
 	/**
```

### Issue A

```text
Agents: Move harness picker section labels above each section

The current harness picker section labels (i.e. Copilot Chat and Local Agent Host) position is really confusing/unintuitive. They look like descriptor labels on the menu item they are placed next to. The result is that it looks like we have duplicate/broken Claude entries in the picker.

We should move these labels so they sit above their respective sections to follow the typical UX pattern for context menu sections elsewhere in VS Code.

Current:

Proposed:
```

---

## P45

### Issue B

```text
Terminal initial hint overlaps with the git info part of zsh prompt

- VS Code Version: 1.108.0
- OS Version: macOS 26.1

1. Open a new terminal in a local git repo.

Additional Context:

The terminal initial chat hint overlaps the git prompt info, (to be specific, `$(git_prompt_info)` from zsh's `PROMPT` config). My .zshrc is configured as

And I noticed that, when zsh is showing the prompt, it lazily shows the git info (in about 100ms). I guess that's why the terminal in VS Code failed to measure the cursor position correctly.

Workaround:

I can just ignore it, or set `terminal.integrated.initialHint` from settings to turn it off.
```

### Fix (pull request)

**on cursor move, clear and recreate terminal initial hint**

```text
fixes #[ref]

Before:
<img width="744" height="330" alt="Screenshot 2026-01-07 at 10 52 07 AM" src="https://github.com/user-attachments/assets/09e3c3f6-dbc7-4247-ae48-cb6d6ef8691b" />

After:
<img width="1077" height="221" alt="Screenshot 2026-01-07 at 10 51 09 AM" src="https://github.com/user-attachments/assets/1d70640e-f3e9-4701-8d3e-e911921b22ad" />
```

`src/vs/workbench/contrib/chat/browser/widget/chatContentParts/media/chatTerminalToolProgressPart.css` (modified, +5/-0)

```diff
@@ -59,6 +59,11 @@
 
 .chat-terminal-content-part .chat-terminal-content-title .chat-terminal-command-block > .rendered-markdown .monaco-tokenized-source {
 	background: transparent !important;
+	border: none !important;
+}
+
+.chat-terminal-content-part .chat-terminal-content-title .rendered-markdown .monaco-tokenized-source {
+	padding: 1px 0px !important;
 }
 
 .chat-terminal-content-part .chat-terminal-content-title .chat-terminal-command-block > .rendered-markdown code {
```

`src/vs/workbench/contrib/terminalContrib/inlineHint/browser/terminal.initialHint.contribution.ts` (modified, +21/-9)

```diff
@@ -81,8 +81,9 @@ export class TerminalInitialHintContribution extends Disposable implements ITerm
 	static get(instance: ITerminalInstance | IDetachedTerminalInstance): TerminalInitialHintContribution | null {
 		return instance.getContribution<TerminalInitialHintContribution>(TerminalInitialHintContribution.ID);
 	}
-	private _decoration: IDecoration | undefined;
+	private readonly _decoration = this._register(new MutableDisposable<IDecoration>());
 	private _xterm: IXtermTerminal & { raw: RawXtermTerminal } | undefined;
+	private readonly _cursorMoveListener = this._register(new MutableDisposable());
 
 	constructor(
 		private readonly _ctx: ITerminalContributionContext | IDetachedCompatibleTerminalContributionContext,
@@ -108,6 +109,12 @@ export class TerminalInitialHintContribution extends Disposable implements ITerm
 		this._register(this._addon.onDidRequestCreateHint(() => this._createHint()));
 	}
 
+	private _disposeHint(): void {
+		this._hintWidget?.remove();
+		this._hintWidget = undefined;
+		this._decoration.clear();
+	}
+
 	private _createHint(): void {
 		const instance = this._ctx.instance instanceof TerminalInstance ? this._ctx.instance : undefined;
 		const commandDetectionCapability = instance?.capabilities.get(TerminalCapability.CommandDetection);
@@ -119,7 +126,7 @@ export class TerminalInitialHintContribution extends Disposable implements ITerm
 			return;
 		}
 
-		if (!this._decoration) {
+		if (!this._decoration.value) {
 			const marker = this._xterm.raw.registerMarker();
 			if (!marker) {
 				return;
@@ -129,13 +136,10 @@ export class TerminalInitialHintContribution extends Disposable implements ITerm
 				return;
 			}
 			this._register(marker);
-			this._decoration = this._xterm.raw.registerDecoration({
+			this._decoration.value = this._xterm.raw.registerDecoration({
 				marker,
 				x: this._xterm.raw.buffer.active.cursorX + 1,
 			});
-			if (this._decoration) {
-				this._register(this._decoration);
-			}
 		}
 
 		this._register(this._xterm.raw.onKey(() => this.dispose()));
@@ -155,11 +159,19 @@ export class TerminalInitialHintContribution extends Disposable implements ITerm
 			}));
 		}
 
-		if (!this._decoration) {
+		// Listen to cursor move and recreate the hint (only if no input has been received)
+		// Fixes #[ref] an issue where the hint would not reposition correctly when the terminal's prompt changed
+		this._cursorMoveListener.value = this._xterm.raw.onCursorMove(() => {
+			if (!inputModel?.value) {
+				this._disposeHint();
+				this._createHint();
+			}
+		});
+
+		if (!this._decoration.value) {
 			return;
 		}
-		this._register(this._decoration);
-		this._register(this._decoration.onRender((e) => {
+		this._register(this._decoration.value.onRender((e) => {
 			if (!this._hintWidget && this._xterm?.isFocused) {
 				const widget = this._register(this._instantiationService.createInstance(TerminalInitialHintWidget, instance));
 				this._addon?.dispose();
```

### Issue A

```text
Fix Overlapping of Suggestion Text with Prompt in VS Code Terminal

In the VS Code terminal, the suggestion text overlaps with the prompt, obscuring the display and reducing readability. This affects user experience during command input. Adjust the positioning or layering of suggestions to prevent overlap with the prompt.

Remote OS version: Linux x64 6.6.87.2-microsoft-standard-WSL2
```

---

## P46

### Issue B

```text
Background: Opening a background session which is done shows `Working...`

Testing #[ref]

https://github.com/user-attachments/assets/e1cecfb0-57bd-4683-9999-0838e2b00063
```

### Fix (pull request)

**cache llm generated thinking headers**

```text
<!-- Thank you for submitting a Pull Request. Please:
* Read our Pull Request guidelines:
  https://github.com/microsoft/vscode/wiki/How-to-Contribute#pull-requests
* Associate an issue with the Pull Request.
* Ensure that the code is up-to-date with the `main` branch.
* Include a description of the proposed changes and how to test them.
-->

fix #[ref]
```

`src/vs/workbench/contrib/chat/browser/widget/chatContentParts/chatSubagentContentPart.ts` (modified, +1/-1)

```diff
@@ -116,7 +116,7 @@ export class ChatSubagentContentPart extends ChatCollapsibleContentPart implemen
 	 * Extracts subagent info (description, agentName, prompt) from a tool invocation.
 	 */
 	private static extractSubagentInfo(toolInvocation: IChatToolInvocation | IChatToolInvocationSerialized): { description: string; agentName: string | undefined; prompt: string | undefined; modelName: string | undefined } {
-		const defaultDescription = localize('chat.subagent.defaultDescription', 'Running subagent...');
+		const defaultDescription = localize('chat.subagent.defaultDescription', 'Running subagent');
 
 		// Only parent subagent tools contain the full subagent info
 		if (!ChatSubagentContentPart.isParentSubagentTool(toolInvocation)) {
```

`src/vs/workbench/contrib/chat/browser/widget/chatContentParts/chatThinkingContentPart.ts` (modified, +87/-0)

```diff
@@ -34,9 +34,11 @@ import { IChatMarkdownAnchorService } from './chatMarkdownAnchorService.js';
 import { ChatMessageRole, ILanguageModelsService } from '../../../common/languageModels.js';
 import './media/chatThinkingContent.css';
 import { IHoverService } from '../../../../../../platform/hover/browser/hover.js';
+import { IStorageService, StorageScope, StorageTarget } from '../../../../../../platform/storage/common/storage.js';
 import { extractImagesFromToolInvocationOutputDetails } from '../../../common/chatImageExtraction.js';
 import { IChatCollapsibleIODataPart } from './chatToolInputOutputContentPart.js';
 import { ChatThinkingExternalResourceWidget } from './chatThinkingExternalResourcesWidget.js';
+import { LocalChatSessionUri, chatSessionResourceToId } from '../../../common/model/chatUri.js';
 import { IEditSessionDiffStats } from '../../../common/editing/chatEditingService.js';
 
 
@@ -140,6 +142,10 @@ interface ILazyThinkingItem {
 type ILazyItem = ILazyToolItem | ILazyThinkingItem;
 const THINKING_SCROLL_MAX_HEIGHT = 200;
 
+const TITLE_CACHE_STORAGE_KEY = 'chat.thinkingTitleCache';
+const TITLE_CACHE_TTL_MS = 7 * 24 * 60 * 60 * 1000; // 7 days
+const TITLE_CACHE_MAX_ENTRIES = 1000;
+
 const enum WorkingMessageCategory {
 	Thinking = 'thinking',
 	Terminal = 'terminal',
@@ -284,6 +290,7 @@ export class ChatThinkingContentPart extends ChatCollapsibleContentPart implemen
 		@IChatMarkdownAnchorService private readonly chatMarkdownAnchorService: IChatMarkdownAnchorService,
 		@ILanguageModelsService private readonly languageModelsService: ILanguageModelsService,
 		@IHoverService hoverService: IHoverService,
+		@IStorageService private readonly storageService: IStorageService,
 	) {
 		const initialText = extractTextFromPart(content);
 		const extractedTitle = extractTitleFromThinkingContent(initialText)
@@ -897,6 +904,7 @@ export class ChatThinkingContentPart extends ChatCollapsibleContentPart implemen
 			return;
 		}
 
+		// Reuse any existing generated title from tool invocations or thinking parts.
 		const existingTitle = this.toolInvocations.find(t => t.generatedTitle)?.generatedTitle
 			?? this.allThinkingParts.find(t => t.generatedTitle)?.generatedTitle;
 		if (existingTitle) {
@@ -907,6 +915,27 @@ export class ChatThinkingContentPart extends ChatCollapsibleContentPart implemen
 			return;
 		}
 
+		// Only check the persisted cache when re-rendering
+		// (all tool invocations are serialized), not during live streaming.
+		const allSerialized = this.toolInvocations.length > 0
+			&& this.toolInvocations.every(t => t.kind === 'toolInvocationSerialized');
+		if (allSerialized) {
+			// Fallback: check the persisted title cache using the last tool call (non-local sessions only)
+			if (!LocalChatSessionUri.isLocalSession(this.element.sessionResource)) {
+				const lastToolInvocation = this.toolInvocations[this.toolInvocations.length - 1];
+				if (lastToolInvocation) {
+					const cachedTitle = this.getCachedTitle(lastToolInvocation.toolCallId);
+					if (cachedTitle) {
+						this.currentTitle = cachedTitle;
+						this.content.generatedTitle = cachedTitle;
+						this.setGeneratedTitleOnAllParts(cachedTitle);
+						this.setFinalizedTitle(cachedTitle);
+						return;
+					}
+				}
+			}
+		}
+
 		// case where we only have one item (tool or edit) in the thinking container and no thinking parts, we want to move it back to its original position
 		if (this.toolInvocationCount === 1 && this.hookCount === 0 && this.currentThinkingValue.trim() === '') {
 			// If singleItemInfo wasn't set (item was lazy/deferred), materialize it now
@@ -966,6 +995,55 @@ export class ChatThinkingContentPart extends ChatCollapsibleContentPart implemen
 		}
 	}
 
+	private loadTitleCache(): Record<string, { title: string; storedAt: number }> {
+		return this.storageService.getObject<Record<string, { title: string; storedAt: number }>>(TITLE_CACHE_STORAGE_KEY, StorageScope.PROFILE) ?? {};
+	}
+
+	private saveTitleCache(cache: Record<string, { title: string; storedAt: number }>): void {
+		if (Object.keys(cache).length === 0) {
+			this.storageService.remove(TITLE_CACHE_STORAGE_KEY, StorageScope.PROFILE);
+		} else {
+			this.storageService.store(TITLE_CACHE_STORAGE_KEY, JSON.stringify(cache), StorageScope.PROFILE, StorageTarget.MACHINE);
+		}
+	}
+
+	private getTitleCacheKey(toolCallId: string): string {
+		return `${chatSessionResourceToId(this.element.sessionResource)}:${toolCallId}`;
+	}
+
+	private getCachedTitle(toolCallId: string): string | undefined {
+		const entry = this.loadTitleCache()[this.getTitleCacheKey(toolCallId)];
+		if (!entry || (Date.now() - entry.storedAt) > TITLE_CACHE_TTL_MS) {
+			return undefined;
+		}
+		return entry.title;
+	}
+
+	private setCachedTitle(toolCallId: string, title: string): void {
+		const cache = this.loadTitleCache();
+		const now = Date.now();
+
+		// Evict expired entries on write
+		for (const key of Object.keys(cache)) {
+			if ((now - cache[key].storedAt) > TITLE_CACHE_TTL_MS) {
+				delete cache[key];
+			}
+		}
+
+		cache[this.getTitleCacheKey(toolCallId)] = { title, storedAt: now };
+
+		// Cap size by dropping oldest entries
+		const keys = Object.keys(cache);
+		if (keys.length > TITLE_CACHE_MAX_ENTRIES) {
+			const sorted = keys.sort((a, b) => cache[a].storedAt - cache[b].storedAt);
+			for (let i = 0; i < sorted.length - TITLE_CACHE_MAX_ENTRIES; i++) {
+				delete cache[sorted[i]];
+			}
+		}
+
+		this.saveTitleCache(cache);
+	}
+
 	private async generateTitleViaLLM(): Promise<void> {
 		const cts = new CancellationTokenSource();
 		const timeout = setTimeout(() => cts.cancel(), 5000);
@@ -1123,6 +1201,15 @@ ${this.hookCount > 0 ? `EXAMPLES WITH BLOCKED CONTENT (from hooks):
 				this.setFinalizedTitle(generatedTitle);
 				this.content.generatedTitle = generatedTitle;
 				this.setGeneratedTitleOnAllParts(generatedTitle);
+
+				// Persist to storage for non-local sessions only
+				if (!LocalChatSessionUri.isLocalSession(this.element.sessionResource)) {
+					const lastTool = this.toolInvocations[this.toolInvocations.length - 1];
+					if (lastTool) {
+						this.setCachedTitle(lastTool.toolCallId, generatedTitle);
+					}
+				}
+
 				return;
 			}
 		} catch (error) {
```

`src/vs/workbench/contrib/chat/test/browser/widget/chatContentParts/chatSubagentContentPart.test.ts` (modified, +2/-2)

```diff
@@ -144,7 +144,7 @@ suite('ChatSubagentContentPart', () => {
 				prompt: 'Test prompt'
 			},
 			originMessage: undefined,
-			invocationMessage: options.invocationMessage ?? 'Running subagent...',
+			invocationMessage: options.invocationMessage ?? 'Running subagent',
 			pastTenseMessage: undefined,
 			source: ToolDataSource.Internal,
 			toolId: options.toolId ?? RunSubagentTool.Id,
@@ -180,7 +180,7 @@ suite('ChatSubagentContentPart', () => {
 				result: 'Test result text'
 			},
 			originMessage: undefined,
-			invocationMessage: 'Running subagent...',
+			invocationMessage: 'Running subagent',
 			pastTenseMessage: undefined,
 			resultDetails: undefined,
 			isConfirmed: { type: ToolConfirmKind.ConfirmationNotNeeded },
```

### Issue A

```text
Opening a previously run CLI chat session shows "Thinking..." for a moment

Testing #[ref]

https://github.com/user-attachments/assets/0734a641-a8d8-46a2-a80b-9e9e7776f999

I ran this session a while ago. If I open it in chat, it shows `Thinking...` as if it's running. Shortly after it switches to what I expected: the message that finalized the chat at the time.
```

---

## P47

### Issue B

```text
The app on start consist asking for screen sharing.

After updating to the latest 1.122.0 on Ubuntu linux, The constantly keeps asking for permittion to share my screen which i do not want to permit,.
This seems malliciouse and looks that lot of other Microsoft products acting as mallicious and insist on collectiong sensitive user data.
I think there is a problem with Microsoft or the company is hacked.
```

### Fix (pull request)

**[cherry-pick] Remove screen sources warmup on startup**

```text
Cherry-pick of #[ref] from `release/1.122`.

Fixes #[ref]
Fixes #[ref]
```

`src/vs/code/electron-main/app.ts` (modified, +0/-14)

```diff
@@ -228,20 +228,9 @@ export class CodeApplication extends Disposable {
 			return false;
 		});
 
-		// Without this, starting recording in the issue reporting wizard takes
-		// a few seconds due to overhead of enumerating sources, so we warm up the sources in advance.
 		let cachedScreenSources: Electron.DesktopCapturerSource[] | undefined;
-		const warmUpScreenSources = () => {
-			desktopCapturer.getSources({
-				types: ['screen'],
-				thumbnailSize: { width: 0, height: 0 },
-			}).then(sources => { cachedScreenSources = sources; }).catch(() => { /* best-effort */ });
-		};
 		const invalidateScreenSourceCache = () => {
 			cachedScreenSources = undefined;
-			if (!isMacintosh || systemPreferences.getMediaAccessStatus('screen') === 'granted') {
-				warmUpScreenSources();
-			}
 		};
 		electronScreen.on('display-added', invalidateScreenSourceCache);
 		electronScreen.on('display-removed', invalidateScreenSourceCache);
@@ -251,9 +240,6 @@ export class CodeApplication extends Disposable {
 			electronScreen.off('display-removed', invalidateScreenSourceCache);
 			electronScreen.off('display-metrics-changed', invalidateScreenSourceCache);
 		}));
-		if (!isMacintosh || systemPreferences.getMediaAccessStatus('screen') === 'granted') {
-			warmUpScreenSources();
-		}
 		session.defaultSession.setDisplayMediaRequestHandler(async (request, callback) => {
 			try {
 				const frame = request.frame;
```

### Issue A

```text
Last update asks for screen sharing permission every time

FOr version 1.122.0 every time vscode is launching asks for screen sharing permissions. I do not know the source and it is not clear why it's asking that.
```

---

## P48

### Issue B

```text
Focus is not visible on `Continue` button

Testing #[ref]

Use the keyboard to tab tot `Continue`. It looks the same as when it's not focused.
```

### Fix (pull request)

**VS Code Onboarding TPI Fixes**

```text
## Summary

Revises the button hierarchy on the **first page (Sign In step)** of the 2026 onboarding wizard to better emphasize the primary action while maintaining accessibility. Also fixes focus visibility across all onboarding steps, adjusts theme label sizing, and improves theme card keyboard navigation and high contrast support.

## Changes

### "Continue with GitHub" button → Primary
- Now uses `--vscode-button-background` / `--vscode-button-foreground` (accent background with white text)
- GitHub logo icon and label explicitly inherit `--vscode-button-foreground` to ensure contrast/accessibility on the accent background

### "Skip" button → Ghost (step 0 only)
- Changed to ghost style on the sign-in step
- Reverts to ghost style on all other steps (consistent)

### "Continue" button → Secondary "Continue without Signing In" (step 0 only)
- Uses secondary button styling to de-emphasize relative to the primary sign-in CTA
- Reverts to standard primary "Continue" / "Get Started" on subsequent steps

### Focus visibility fixes
- Primary-colored buttons (Continue, Install, Continue with GitHub) now use a **double-ring box-shadow** focus pattern — inner ring matches card background, outer ring uses `focusBorder` — ensuring focus is always visible regardless of theme
- Added `:focus-visible` styling for doc links (Agents tutorial) with proper outline
- Fixed focus ring clipping on Agents tutorial link by adding padding to parent container
- Increased `outline-offset` to 2px on all standard buttons

### Theme card accessibility
- Made theme cards individually tabbable (`tabindex="0"`) instead of roving tabindex radio group
- Separated focus indicator (outline ring, outside the card) from selected indicator (border + box-shadow, hugging the card) so keyboard position and current selection are visually distinct
- Added high contrast overrides using `contrastBorder` / `contrastActiveBorder` for `hc-black` and `hc-light` themes
- Fixed focus ring clipping by changing `step-content` overflow to visible and adding grid padding

### Theme label sizing
- Bumped theme card label `font-size` from 10px to 12px to align with other button/label text

### Files changed
- `src/vs/workbench/contrib/welcomeOnboarding/browser/media/variationA.css` — Button styling, focus rings, theme labels, HC overrides
- `src/vs/workbench/contrib/welcomeOnboarding/browser/onboardingVariationA.ts` — Step-aware button state logic, theme card tabindex

Fixes: #[ref]
Fixes: #[ref]
Fixes: #[ref]
Fixes: #[ref]
Fixes: #[ref]
```

`src/vs/workbench/contrib/welcomeOnboarding/browser/media/variationA.css` (modified, +78/-11)

```diff
@@ -132,7 +132,7 @@
 	display: flex;
 	flex-direction: column;
 	min-height: 0;
-	overflow: hidden;
+	overflow: visible;
 }
 
 .onboarding-a-footer {
@@ -167,14 +167,21 @@
 
 .onboarding-a-btn:focus-visible {
 	outline: 2px solid var(--vscode-focusBorder);
-	outline-offset: 1px;
+	outline-offset: 2px;
 }
 
 .onboarding-a-btn-primary {
 	background: var(--vscode-button-background);
 	color: var(--vscode-button-foreground);
 }
 
+.onboarding-a-btn-primary:focus-visible {
+	outline: none;
+	box-shadow:
+		0 0 0 2px var(--vscode-editorWidget-background, #252526),
+		0 0 0 4px var(--vscode-focusBorder);
+}
+
 .onboarding-a-btn-primary:hover {
 	background: var(--vscode-button-hoverBackground);
 }
@@ -203,6 +210,19 @@
 	color: var(--vscode-editor-foreground);
 }
 
+.onboarding-a-btn-tertiary {
+	background: transparent;
+	color: var(--vscode-descriptionForeground);
+	border: none;
+	padding: 6px 16px;
+	font-size: 13px;
+	cursor: pointer;
+}
+
+.onboarding-a-btn-tertiary:hover {
+	color: var(--vscode-editor-foreground);
+}
+
 /* Sign-In step */
 .onboarding-a-signin {
 	display: grid;
@@ -376,7 +396,7 @@
 
 .onboarding-a-signin-btn:focus-visible {
 	outline: 2px solid var(--vscode-focusBorder);
-	outline-offset: 1px;
+	outline-offset: 2px;
 }
 
 .onboarding-a-signin-btn-label {
@@ -472,6 +492,7 @@
 	display: grid;
 	grid-template-columns: repeat(4, minmax(0, 1fr));
 	gap: 10px;
+	padding: 4px;
 }
 
 .onboarding-a-theme-grid.theme-grid-expanded {
@@ -502,6 +523,29 @@
 	box-shadow: 0 0 0 1px var(--vscode-focusBorder, #007acc);
 }
 
+.monaco-workbench.hc-black .onboarding-a-theme-card,
+.monaco-workbench.hc-light .onboarding-a-theme-card {
+	border-width: 2px;
+	border-color: var(--vscode-contrastBorder);
+}
+
+.monaco-workbench.hc-black .onboarding-a-theme-card:hover,
+.monaco-workbench.hc-light .onboarding-a-theme-card:hover {
+	border-color: var(--vscode-contrastActiveBorder, var(--vscode-focusBorder));
+}
+
+.monaco-workbench.hc-black .onboarding-a-theme-card:focus-visible,
+.monaco-workbench.hc-light .onboarding-a-theme-card:focus-visible {
+	outline: 2px solid var(--vscode-contrastActiveBorder, var(--vscode-focusBorder));
+	outline-offset: 2px;
+}
+
+.monaco-workbench.hc-black .onboarding-a-theme-card.selected,
+.monaco-workbench.hc-light .onboarding-a-theme-card.selected {
+	border-color: var(--vscode-contrastActiveBorder, var(--vscode-focusBorder));
+	box-shadow: 0 0 0 1px var(--vscode-contrastActiveBorder, var(--vscode-focusBorder));
+}
+
 .onboarding-a-theme-preview {
 	overflow: hidden;
 }
@@ -514,7 +558,7 @@
 
 .onboarding-a-theme-label {
 	padding: 4px 6px;
-	font-size: 10px;
+	font-size: 12px;
 	font-weight: 500;
 	text-align: center;
 	color: var(--vscode-editor-foreground);
@@ -720,7 +764,7 @@
 	align-items: center;
 	gap: 16px;
 	margin-top: auto;
-	padding-top: 10px;
+	padding: 14px 4px 4px 4px;
 }
 
 /* Tip banner */
@@ -788,6 +832,12 @@
 	text-decoration: underline;
 }
 
+.onboarding-a-doc-link:focus-visible {
+	outline: 2px solid var(--vscode-focusBorder);
+	outline-offset: 2px;
+	border-radius: 2px;
+}
+
 /* Sign-in icon row */
 .onboarding-a-signin-icon-row {
 	display: flex;
@@ -826,13 +876,28 @@
 }
 
 .onboarding-a-signin-btn.primary {
-	background: var(--vscode-editor-background);
-	border-color: var(--vscode-focusBorder);
-	box-shadow: 0 0 0 1px color-mix(in srgb, var(--vscode-focusBorder) 18%, transparent);
+	background: var(--vscode-button-background);
+	color: var(--vscode-button-foreground);
+	border-color: var(--vscode-button-background);
 }
 
 .onboarding-a-signin-btn.primary:hover {
-	background: var(--vscode-list-hoverBackground);
+	background: var(--vscode-button-hoverBackground);
+}
+
+.onboarding-a-signin-btn.primary:focus-visible {
+	outline: none;
+	box-shadow:
+		0 0 0 2px var(--vscode-editorWidget-background, #252526),
+		0 0 0 4px var(--vscode-focusBorder);
+}
+
+.onboarding-a-signin-btn.primary .onboarding-a-provider-mark.github .codicon {
+	color: var(--vscode-button-foreground);
+}
+
+.onboarding-a-signin-btn.primary .onboarding-a-signin-btn-label {
+	color: var(--vscode-button-foreground);
 }
 
 @media (max-width: 720px) {
@@ -1019,8 +1084,10 @@
 }
 
 .onboarding-a-ext-install:focus-visible {
-	outline: 2px solid var(--vscode-focusBorder);
-	outline-offset: 1px;
+	outline: none;
+	box-shadow:
+		0 0 0 2px var(--vscode-editorWidget-background, #252526),
+		0 0 0 4px var(--vscode-focusBorder);
 }
 
 .onboarding-a-ext-install.installed {
```

`src/vs/workbench/contrib/welcomeOnboarding/browser/onboardingVariationA.ts` (modified, +24/-5)

```diff
@@ -224,6 +224,9 @@ export class OnboardingVariationA extends Disposable implements IOnboardingServi
 			if (this._isLastStep()) {
 				this._logAction('complete');
 				this._dismiss('complete');
+			} else if (this.currentStepIndex === 0) {
+				this._logAction('continueWithoutSignIn');
+				this._nextStep();
 			} else {
 				this._logAction('next');
 				this._nextStep();
@@ -400,11 +403,25 @@ export class OnboardingVariationA extends Disposable implements IOnboardingServi
 			this.backButton.style.display = this.currentStepIndex === 0 ? 'none' : '';
 		}
 		if (this.nextButton) {
-			this.nextButton.textContent = this._isLastStep()
-				? localize('onboarding.getStarted', "Get Started")
-				: localize('onboarding.next', "Continue");
+			if (this.currentStepIndex === 0) {
+				// Sign-in step: secondary "Continue without Signing In"
+				this.nextButton.className = 'onboarding-a-btn onboarding-a-btn-secondary';
+				this.nextButton.textContent = localize('onboarding.continueWithoutSignIn', "Continue without Signing In");
+			} else if (this._isLastStep()) {
+				this.nextButton.className = 'onboarding-a-btn onboarding-a-btn-primary';
+				this.nextButton.textContent = localize('onboarding.getStarted', "Get Started");
+			} else {
+				this.nextButton.className = 'onboarding-a-btn onboarding-a-btn-primary';
+				this.nextButton.textContent = localize('onboarding.next', "Continue");
+			}
 		}
 		if (this.skipButton && this.footerLeft) {
+			if (this.currentStepIndex === 0) {
+				// Sign-in step: ghost Skip button
+				this.skipButton.className = 'onboarding-a-btn onboarding-a-btn-ghost';
+			} else {
+				this.skipButton.className = 'onboarding-a-btn onboarding-a-btn-ghost';
+			}
 			if (this._isLastStep()) {
 				this.skipButton.style.display = 'none';
 				// Show sign-in nudge in footer
@@ -679,8 +696,10 @@ export class OnboardingVariationA extends Disposable implements IOnboardingServi
 		for (const theme of themes) {
 			this._createThemeCard(themeGrid, theme, themeCards);
 		}
-		const selectedThemeIndex = themes.findIndex(t => t.id === this.selectedThemeId);
-		this._setupRadioGroupNavigation(themeCards, Math.max(0, selectedThemeIndex));
+		// Make all theme cards individually tabbable
+		for (const card of themeCards) {
+			card.setAttribute('tabindex', '0');
+		}
 
 		// Keyboard Mapping section — only shown when another editor is detected
 		const keymapOptions = this._detectedEditorIds
```

### Issue A

```text
Walkthrough: unable to see if Continue button has focus

Testing #[ref]

The "Continue with GitHub" button has a border that is very similar to the focus border, making it look like it always focused. In combination with the "Continue" button that has the same color as the focus border, it's difficult to see when the "Continue" button has focus when tabbing through controls.

In the following screenshot the "Continue" button has focus:
```

---

## P49

### Issue B

```text
[Unhandled Error] potential listener LEAK detected, popular

## Error Message
`

## Stack Trace
&nbsp;&nbsp;&nbsp;&nbsp;at a.create ([./src/vs/base/common/event.ts:1062:14](https://github.com/microsoft/vscode/blob/fc23f2d26631c6a2c4bf9f69506ea74c90a32804/src/vs/base/common/event.ts#L1062)) 
&nbsp;&nbsp;&nbsp;&nbsp;at i0e._event [as onDidDisposeSession] ([./src/vs/base/common/event.ts:1262:33](https://github.com/microsoft/vscode/blob/fc23f2d26631c6a2c4bf9f69506ea74c90a32804/src/vs/base/common/event.ts#L1262)) 
&nbsp;&nbsp;&nbsp;&nbsp;at aze.registerTerminalInstanceWithToolSession ([./src/vs/workbench/contrib/terminalContrib/chat/browser/terminalChatService.ts:107:35](https://github.com/microsoft/vscode/blob/fc23f2d26631c6a2c4bf9f69506ea74c90a32804/src/vs/workbench/contrib/terminalContrib/chat/browser/terminalChatService.ts#L107)) 
&nbsp;&nbsp;&nbsp;&nbsp;at Fh._initTerminal ([./src/vs/workbench/contrib/terminalContrib/chatAgentTools/browser/tools/runInTerminalTool.ts:1511:0](https://github.com/microsoft/vscode/blob/fc23f2d26631c6a2c4bf9f69506ea74c90a32804/src/vs/workbench/contrib/terminalContrib/chatAgentTools/browser/tools/runInTerminalTool.ts#L1511)) 
&nbsp;&nbsp;&nbsp;&nbsp;at Fh.invoke ([./src/vs/workbench/contrib/terminalContrib/chatAgentTools/browser/tools/runInTerminalTool.ts:1033:0](https://github.com/microsoft/vscode/blob/fc23f2d26631c6a2c4bf9f69506ea74c90a32804/src/vs/workbench/contrib/terminalContrib/chatAgentTools/browser/tools/runInTerminalTool.ts#L1033)) 
&nbsp;&nbsp;&nbsp;&nbsp;at MN.invokeTool ([./src/vs/workbench/contrib/chat/browser/tools/languageModelToolsService.ts:642:0](https://github.com/microsoft/vscode/blob/fc23f2d26631c6a2c4bf9f69506ea74c90a32804/src/vs/workbench/contrib/chat/browser/tools/languageModelToolsService.ts#L642)) 
&nbsp;&nbsp;&nbsp;&nbsp;at async FLt.$invokeTool ([./src/vs/workbench/api/browser/mainThreadLanguageModelTools.ts:63:17](https://github.com/microsoft/vscode/blob/fc23f2d26631c6a2c4bf9f69506ea74c90a32804/src/vs/workbench/api/browser/mainThreadLanguageModelTools.ts#L63))

## Details
| Property | Value |
| --- | --- |
| Bucket ID | [`fd75e0d7-50e3-ed73-bc29-03f9c0ad9429`](https://errors.code.visualstudio.com/bucket/fd75e0d7-50e3-ed73-bc29-03f9c0ad9429?product=VSCode&commit=fc23f2d26631c6a2c4bf9f69506ea74c90a32804) |
| Version | 1.115.0-insider |
| Commit | [`fc23f2d2`](https://insiders.vscode.dev/github/microsoft/vscode/tree/fc23f2d26631c6a2c4bf9f69506ea74c90a32804) |
| Last Seen | Wed Apr 01 2026 23:55:59 GMT+0000 (Coordinated Universal Time) |
| Platforms | Linux, Mac, Windows |
| Product | VSCode |

---
*This issue was automatically created from the VS Code Errors Dashboard*
```

### Fix (pull request)

**Fix listener LEAK in chatTerminalToolProgressPart.ts**

```text
`_initializeTerminalActions()` was called twice in the constructor—once directly, once via `whenConnected.then()`—creating a race condition. Both async calls would yield at `await getTerminalInstanceByToolSessionId()`, then both pass the `if (!this._terminalSessionRegistration)` guard before either sets it, registering duplicate `onDidRegisterTerminalInstanceWithToolSession` listeners per instance. At scale this produced 2500+ leaked listeners on the `TerminalChatService` emitter (2.2M hits, 142K affected users).

- Consolidated to a single `whenConnected.then()` call with `isDisposed` guard
- Eliminates the concurrent async race and the untracked fire-and-forget promise

```typescript
// Before: race condition from two concurrent async calls
this._initializeTerminalActions();
this._terminalService.whenConnected.then(() => this._initializeTerminalActions());

// After: single call, guarded against post-disposal execution
this._terminalService.whenConnected.then(() => {
    if (!this._store.isDisposed) {
        this._initializeTerminalActions();
    }
});
```

> [!WARNING]
>
> <details>
> <summary>Firewall rules blocked me from connecting to one or more addresses (expand for details)</summary>
>
> #### I tried to connect to the following addresses, but was blocked by firewall rules:
>
> - `redirector.gvt1.com`
>   - Triggering command: `/proc/self/exe /proc/self/exe --type=utility --utility-sub-type=network.mojom.NetworkService --lang=en-US --service-sandbox-type=none --no-sandbox --crashpad-handler-pid=8782 --enable-crash-reporter=73aba83a-1c98-4b01-bf09-5d884e41de02,no_channel --user-data-dir=/tmp/vscode-tests-1775755607354 --shared-files=v8_context_snapshot_data:100 --field-trial-handle=3,i,12189320381389032338,17489588667478207033,262144 --enable-features=PdfUseShowSaveFilePicker --disable-features=LocalNetworkAccessChecks,ScreenAIOCREnabled,SpareRendererForSitePerProcess,TraceSiteInstanceGetProcessCreation --variations-seed-version --trace-process-track-uuid=3190708989122997041 node_modules/.bin/sh ces --sourceMap` (dns block)
>   - Triggering command: `.build/electron/code-oss .build/electron/code-oss test/unit/electron/index.js --crash-reporter-directory=/home/REDACTED/work/vscode/vscode/.build/crashes --run src/vs/workbench/contrib/chat/test/browser/widget/chatContentParts/chatTerminalToolProgressPart.test.ts /vscode/vscode/efalse /tsconfig.json k/vscode/node_mo--inlineSources s false --sourceMap node node xtensions/notebook-renderers/tsconfig.json --pretty false --sourceMap --inlineSources nfig.json dules/.bin/node ty false --sourcsh --sourceMap --inlineSources node` (dns block)
>
> If you need me to access, download, or install something from one of these locations, you can either:
>
> - Configure [Actions setup steps](https://gh.io/copilot/actions-setup-steps) to set up my environment, which run before the firewall is enabled
> - Add the appropriate URLs or hosts to the custom allowlist in this repository's [Copilot coding agent sett
```

`src/vs/workbench/contrib/chat/browser/widget/chatContentParts/toolInvocationParts/chatTerminalToolProgressPart.ts` (modified, +12/-2)

```diff
@@ -462,8 +462,18 @@ export class ChatTerminalToolProgressPart extends BaseChatToolInvocationSubPart
 				},
 			}
 		));
-		this._initializeTerminalActions();
-		this._terminalService.whenConnected.then(() => this._initializeTerminalActions());
+		let didInitializeTerminalActions = false;
+		const initializeTerminalActionsOnce = () => {
+			if (didInitializeTerminalActions || this._store.isDisposed) {
+				return;
+			}
+			didInitializeTerminalActions = true;
+			this._initializeTerminalActions();
+		};
+		initializeTerminalActionsOnce();
+		this._terminalService.whenConnected.then(() => {
+			initializeTerminalActionsOnce();
+		});
 
 		// Listen for continue in background — sets context key so toolbar auto-hides the action
 		const terminalToolSessionId = this._terminalData.terminalToolSessionId;
```

### Issue A

```text
[042/d9f] potential listener LEAK in chatTerminalToolProgressPart.ts

## Error Message

## Stack Trace

**Primary bucket (`f9a4e690`):**

**Related bucket (`ea8af029`) — same file, different leak path:**
`

## Details
| Property | Value |
| --- | --- |
| Primary Bucket ID | [`f9a4e690-4f46-5720-8ddc-ad6e4362233e`](https://errors.code.visualstudio.com/bucket/f9a4e690-4f46-5720-8ddc-ad6e4362233e?product=VSCode) |
| Related Bucket ID | [`ea8af029-2149-4b37-513c-8d86d2220d1b`](https://errors.code.visualstudio.com/bucket/ea8af029-2149-4b37-513c-8d86d2220d1b?product=VSCode) |
| Version | 1.112.0 |
| Commit | [`07ff9d61`]((insiders.vscode.dev/redacted) |
| Last Seen | 2026-03-23 |
| Combined Hits | 2.2M |
| Combined Affected Users | 142.5K |
| Platforms | Linux, Mac, Windows |
| Product | VSCode |

## Analysis

Multiple listener LEAK errors originate from `chatTerminalToolProgressPart.ts` in the chat terminal tool progress component. Two distinct leak paths are observed:

1. **Bucket `f9a4e690`** (1.2M hits / 64.9K users): Leak occurs during construction at line 1082 and line 356, triggered via `createToolInvocationSubPart` in `chatToolInvocationPart.ts`.
2. **Bucket `ea8af029`** (1M hits / 77.6K users): Leak occurs in `_initializeTerminalActions` at line 596, triggered via the `onDidContinueInBackground` event listener.

Both are new in 1.112.0 and appear across insiders and stable builds. The trend is **increasing** — this is a significant leak introduced with recent chat terminal tool progress changes.

---
*This issue was automatically created from error telemetry triage*

> Generated by [errors-triage](https://github.com/microsoft/vscode-errors/actions/runs/23552236369) · [◷](https://github.com/search?q=repo%3Amicrosoft%2Fvscode+is%3Aissue+%22gh-aw-workflow-call-id%3A+microsoft%2Fvscode-errors%2Ferrors-triage%22&type=issues)
```

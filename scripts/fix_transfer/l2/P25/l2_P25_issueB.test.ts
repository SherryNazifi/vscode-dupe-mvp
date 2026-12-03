/*---------------------------------------------------------------------------------------------
 *  L2 fix-transfer test, pair P25 (duplicate group).
 *  Issue B #300589: PowerShell auto-approve misparses `--format=fuller`. B's exact command
 *      git -C c:/git/repro-repo show --stat --summary --format=fuller 398d21f64d663
 *  is logged as two sub-commands ["... --summary --format", "398d21f64d663"], so the
 *  `git show` allow rule does not approve it. Expected (B): one PowerShell sub-command.
 *  Control: B's own workaround (`"--format=fuller"` quoted) already parses as one.
 *
 *  Same harness as treeSitterCommandParser.test.ts (real tree-sitter PowerShell grammar).
 *  Install at: src/vs/workbench/contrib/terminalContrib/chatAgentTools/test/electron-browser/l2_P25_issueB.test.ts
 *  Run: ./scripts/test.sh --run src/vs/workbench/contrib/terminalContrib/chatAgentTools/test/electron-browser/l2_P25_issueB.test.ts
 *--------------------------------------------------------------------------------------------*/

import { deepStrictEqual } from 'assert';
import { Schemas } from '../../../../../../base/common/network.js';
import { ensureNoDisposablesAreLeakedInTestSuite } from '../../../../../../base/test/common/utils.js';
import { ITreeSitterLibraryService } from '../../../../../../editor/common/services/treeSitter/treeSitterLibraryService.js';
import { FileService } from '../../../../../../platform/files/common/fileService.js';
import type { TestInstantiationService } from '../../../../../../platform/instantiation/test/common/instantiationServiceMock.js';
import { NullLogService } from '../../../../../../platform/log/common/log.js';
import { TreeSitterLibraryService } from '../../../../../services/treeSitter/browser/treeSitterLibraryService.js';
import { workbenchInstantiationService } from '../../../../../test/browser/workbenchTestServices.js';
import { TestIPCFileSystemProvider } from '../../../../../test/electron-browser/workbenchTestServices.js';
import { TreeSitterCommandParser, TreeSitterCommandParserLanguage } from '../../browser/treeSitterCommandParser.js';

suite('L2 P25 issue B: PowerShell --flag=value split into sub-commands', () => {
	const store = ensureNoDisposablesAreLeakedInTestSuite();

	let instantiationService: TestInstantiationService;
	let parser: TreeSitterCommandParser;

	setup(() => {
		const fileService = store.add(new FileService(new NullLogService()));
		const fileSystemProvider = new TestIPCFileSystemProvider();
		store.add(fileService.registerProvider(Schemas.file, fileSystemProvider));

		instantiationService = workbenchInstantiationService({
			fileService: () => fileService,
		}, store);

		const treeSitterLibraryService = store.add(instantiationService.createInstance(TreeSitterLibraryService));
		treeSitterLibraryService.isTest = true;
		instantiationService.stub(ITreeSitterLibraryService, treeSitterLibraryService);

		parser = store.add(instantiationService.createInstance(TreeSitterCommandParser));
	});

	test('control: B\'s quoted workaround parses as one sub-command', async () => {
		const cmd = 'git -C c:/git/repro-repo show --stat --summary "--format=fuller" 398d21f64d663';
		deepStrictEqual(await parser.extractSubCommands(TreeSitterCommandParserLanguage.PowerShell, cmd), [cmd]);
	});

	test('BUG: B\'s exact command parses as one sub-command', async () => {
		const cmd = 'git -C c:/git/repro-repo show --stat --summary --format=fuller 398d21f64d663';
		deepStrictEqual(await parser.extractSubCommands(TreeSitterCommandParserLanguage.PowerShell, cmd), [cmd]);
	});
});

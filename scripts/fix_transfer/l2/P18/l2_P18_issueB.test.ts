/*---------------------------------------------------------------------------------------------
 *  L2 fix-transfer test, pair P18 (non-duplicate group).
 *  Issue B #322535: "The generated VS Code ADML policy files are not valid XML" — en-us/VSCode.adml
 *  fails XML parsing around the chat plugin policy description strings.
 *
 *  Generates the en-us ADML exactly as build/lib/policies/policyGenerator.ts does (real
 *  policyData.jsonc of the checked-out commit -> Policy objects -> renderGP), then checks it is
 *  well-formed XML with libxml2's xmllint. No translations (they need the network), so only
 *  en-us is checked; B also lists de-de.
 *  Install at: build/lib/test/l2_P18_issueB.test.ts ; run: cd build && node --test lib/test/l2_P18_issueB.test.ts
 *--------------------------------------------------------------------------------------------*/

import assert from 'assert';
import { execFileSync } from 'child_process';
import { promises as fs, mkdtempSync, writeFileSync } from 'fs';
import os from 'os';
import path from 'path';
import { suite, test } from 'node:test';
import * as JSONC from 'jsonc-parser';
import type { ExportedPolicyDataDto, CategoryDto } from '../policies/policyDto.ts';
import { BooleanPolicy } from '../policies/booleanPolicy.ts';
import { NumberPolicy } from '../policies/numberPolicy.ts';
import { ObjectPolicy } from '../policies/objectPolicy.ts';
import { StringEnumPolicy } from '../policies/stringEnumPolicy.ts';
import { StringPolicy } from '../policies/stringPolicy.ts';
import type { Policy, ProductJson } from '../policies/types.ts';
import { renderGP } from '../policies/render.ts';

const PolicyTypes = [BooleanPolicy, NumberPolicy, StringEnumPolicy, StringPolicy, ObjectPolicy];

// Same conversion as policyGenerator.ts parsePolicies() (not exported there).
function parsePolicies(policyData: ExportedPolicyDataDto): Policy[] {
	const categories = new Map<string, CategoryDto>();
	for (const category of policyData.categories) {
		categories.set(category.key, category);
	}
	const policies: Policy[] = [];
	for (const policy of policyData.policies) {
		const category = categories.get(policy.category);
		if (!category) {
			throw new Error(`Unknown category: ${policy.category}`);
		}
		let result: Policy | undefined;
		for (const policyType of PolicyTypes) {
			if (result = policyType.from(category, policy)) {
				break;
			}
		}
		if (!result) {
			throw new Error(`Unsupported policy type: ${policy.type} for policy ${policy.name}`);
		}
		policies.push(result);
	}
	return policies;
}

async function renderEnUsAdml(): Promise<string> {
	const root = path.join(import.meta.dirname, '../../..');
	const product: ProductJson = JSON.parse(await fs.readFile(path.join(root, 'product.json'), 'utf8'));
	const data = JSONC.parse(await fs.readFile(path.join(root, 'build/lib/policies/policyData.jsonc'), 'utf8')) as ExportedPolicyDataDto;
	const { adml } = renderGP(product, parsePolicies(data), []);
	const enUs = adml.find(a => a.languageId === 'en-us');
	assert.ok(enUs, 'en-us ADML rendered');
	return enUs.contents.replace(/\r?\n/g, '\n');
}

function xmllint(xml: string): { ok: boolean; stderr: string } {
	const file = path.join(mkdtempSync(path.join(os.tmpdir(), 'l2-p18-')), 'VSCode.adml');
	writeFileSync(file, xml);
	try {
		execFileSync('xmllint', ['--noout', file], { stdio: ['ignore', 'pipe', 'pipe'] });
		return { ok: true, stderr: '' };
	} catch (e: any) {
		return { ok: false, stderr: String(e.stderr) };
	}
}

suite('L2 P18 issue B: generated ADML must be valid XML', () => {
	test('control: the rendered ADML includes the chat plugin policy strings B points at', async () => {
		const xml = await renderEnUsAdml();
		assert.ok(xml.includes('chat_plugins_enabledPlugins_policy'), 'enabledPlugins policy string present');
		assert.ok(xml.includes('chat_plugins_extraMarketplaces_policy'), 'extraMarketplaces policy string present');
	});

	test('BUG: en-us/VSCode.adml is well-formed XML', async () => {
		const result = xmllint(await renderEnUsAdml());
		assert.ok(result.ok, `xmllint rejected the ADML:\n${result.stderr.slice(0, 1500)}`);
	});
});

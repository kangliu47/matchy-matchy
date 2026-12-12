import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from 'typescript';
const source = readFileSync(new URL('../src/keyboard.ts', import.meta.url), 'utf8');
const output = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext } }).outputText;
const { keyboardAction } = await import(`data:text/javascript;base64,${Buffer.from(output).toString('base64')}`);
globalThis.Element = class { constructor(kind) { this.kind = kind; } closest(selector) {
  if (selector.startsWith('form,')) return ['form', 'text', 'editable', 'select'].includes(this.kind);
  if (selector.startsWith('button,')) return ['button', 'link'].includes(this.kind);
  return this.kind === 'radio';
} };
const action = (key, kind = 'heading', extra = {}) => keyboardAction({ key, target: new Element(kind), ...extra });
for (const [key, expected] of [['1', 0], ['2', 1], ['3', 2], ['Enter', 'confirm'], ['ArrowLeft', 'left'], ['ArrowRight', 'right']]) {
  assert.equal(action(key), expected);
  for (const flag of ['altKey', 'ctrlKey', 'metaKey', 'shiftKey', 'isComposing', 'defaultPrevented']) assert.equal(action(key, 'heading', { [flag]: true }), null);
  assert.equal(action(key, 'heading', { keyCode: 229 }), null);
  assert.equal(action(key, 'heading', { repeat: true }), 'block-repeat');
  for (const kind of ['form', 'text', 'editable', 'select', 'button', 'link']) assert.equal(action(key, kind), null);
}
assert.equal(action('Enter', 'button', { repeat: true }), 'block-repeat');
assert.equal(action(' ', 'button', { repeat: true }), 'block-repeat');
assert.equal(action('ArrowRight', 'radio'), null);
assert.equal(action('2', 'radio'), 1);
assert.equal(action('Enter', 'radio'), 'confirm');
assert.equal(action('Enter', 'form', { repeat: true }), 'block-repeat');
assert.equal(action('1', 'text', { repeat: true }), null);
assert.equal(action('Escape'), null);
console.log('Keyboard policy assertions passed: selection, native controls, editing, IME, modifiers, held keys.');

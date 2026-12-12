// Shared policy: document shortcuts must never compete with editing or native actions.
export function keyboardAction(event: KeyboardEvent): number | 'left' | 'right' | 'confirm' | 'block-repeat' | null {
  if (event.defaultPrevented || event.isComposing || event.keyCode === 229 || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return null;
  if (event.repeat && event.key === 'Enter') return 'block-repeat';
  const target = event.target instanceof Element ? event.target : null;
  if (target?.closest('form, textarea, select, [contenteditable]:not([contenteditable="false"]), input:not([type="radio"]):not([type="button"]):not([type="submit"])')) return null;
  const key = event.key;
  if (event.repeat) return ['Enter', ' ', '1', '2', '3', 'ArrowLeft', 'ArrowRight'].includes(key) ? 'block-repeat' : null;
  if (target?.closest('button, a, input[type="button"], input[type="submit"]')) return null;
  if (key === 'Enter') return 'confirm';
  if (['1', '2', '3'].includes(key)) return Number(key) - 1;
  // Keep native radio arrow navigation, including its focus and checked state.
  if (target?.closest('input[type="radio"]')) return null;
  return key === 'ArrowLeft' ? 'left' : key === 'ArrowRight' ? 'right' : null;
}

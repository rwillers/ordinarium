// The service editor and list use aria-hidden for their existing overlay dialogs.
(() => {
	const overlays = document.querySelectorAll('#page .share-modal[aria-hidden]')
	if (!overlays.length) return
	const controls = modal => [...modal.querySelectorAll(
		'button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), a[href], summary, [tabindex="0"]'
	)].filter(el => el.tabIndex >= 0 && el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden')
	// Keep the actual error, retry and conflict controls reachable while
	// the rest of the editor is inert. Preserve their existing listeners.
	const problem = document.querySelector('#save-problem')
	const home = document.createComment('Editor save feedback')
	problem?.before(home)
	let opener
	let active
	let inactive = []
	document.addEventListener('click', event => {
		if (active) return
		const trigger = event.target.closest('button, a')
		if (!trigger) return
		opener = trigger.closest('[data-dropdown-menu]')?.querySelector('[data-dropdown-toggle]') || trigger
	}, true)

	function update() {
		const modal = [...overlays].find(el => el.getAttribute('aria-hidden') === 'false')
		if (active === modal) return
		inactive.forEach(el => el.inert = false)
		inactive = []
		active = modal
		if (problem) {
			if (modal) modal.querySelector('[role="dialog"] h3').after(problem)
			else home.after(problem)
		}
		if (!modal) {
			if (opener?.isConnected) opener.focus({ preventScroll: true })
			return
		}
		if (!opener) opener = document.activeElement
		for (let node = modal; node && node !== document.body; node = node.parentElement) {
			for (const sibling of node.parentElement.children) {
				if (sibling === node || sibling.inert || sibling.tagName === 'SCRIPT') continue
				inactive.push(sibling)
				sibling.inert = true
			}
		}
		if (!modal.contains(document.activeElement)) controls(modal)[0]?.focus()
	}
	const observer = new MutationObserver(update)
	overlays.forEach(el => observer.observe(el, { attributes: true, attributeFilter: ['aria-hidden'] }))
	update()
	document.addEventListener('keydown', event => {
		if (!active) return
		if (event.key === 'Escape') {
			event.preventDefault()
			event.stopImmediatePropagation()
			active.querySelector('.share-modal-backdrop')?.click()
		}
		if (event.key !== 'Tab') return
		const list = controls(active)
		const index = list.indexOf(document.activeElement)
		if (index < 0 || (event.shiftKey ? index === 0 : index === list.length - 1)) {
			event.preventDefault()
			list[event.shiftKey ? list.length - 1 : 0]?.focus()
		}
	}, true)
})()

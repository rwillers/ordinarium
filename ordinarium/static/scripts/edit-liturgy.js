// Use Plan's rows as the dialog model. Heading text is neither unique nor stable.
(() => {
	const reader = document.querySelector('#editable-liturgy')
	const stale = document.querySelector('#liturgy-stale')
	const reload = document.querySelector('#reload-service')
	const revisionField = document.querySelector('[data-history] [name=revision]')
	reload.href = location.href
	let renderedRevision = revisionField.value
	let pending

	const readings = {lesson_1: 'The First Lesson', lesson_2: 'The Second Lesson', psalm: 'The Psalm', gospel: 'The Gospel'}
	function bindActions() {
		const rows = new Map([...document.querySelectorAll('.plan-row[data-plan-token], .extra-reading[data-plan-token]')]
			.map(row => [row.dataset.planToken, row]))
		for (const section of reader.querySelectorAll('[data-edit-token]')) {
			const row = rows.get(section.dataset.editToken)
			const heading = section.querySelector('h3')
			if (!heading || !row || !row.querySelector('[data-custom-edit], [data-service-option-edit]')) continue
			const reading = readings[row.dataset.lessonKind]
			if (reading && !row.dataset.customId) heading.textContent = reading
			const label = row.dataset.customId ? 'Edit text' :
				row.dataset.lessonKind ? 'Change reading' :
				row.dataset.properKey === 'collect_of_the_day' ? 'Change collect' :
				row.dataset.properKey ? 'Change preface' :
				row.hasAttribute('data-offertory-row') ? 'Change sentence' : 'Set options'
			const group = document.createElement('div')
			group.className = 'liturgy-heading'
			const action = document.createElement('button')
			action.type = 'button'
			action.textContent = label
			action.setAttribute('aria-haspopup', 'dialog')
			const title = row.dataset.customTitle || reading || row.dataset.ordinaryDetailedTitle || heading.textContent.trim()
			action.setAttribute('aria-label', label + ' · ' + title)
			action.addEventListener('click', () => {
				if (saver.conflict) return
				if (pending) {
					document.querySelector("#save-feedback").textContent = "Refreshing liturgy…"
					return
				}
				if (row.dataset.customId) {
					openCustomModal({ type: 'edit', id: row.dataset.customId, title: row.dataset.customTitle, text: row.dataset.customText })
				} else {
					openServiceOptionModal(row)
				}
			})
			heading.before(group)
			group.append(heading, action)
		}
	}

	async function refresh() {
		const revision = revisionField.value
		if (revision === renderedRevision || document.querySelector('.share-modal[aria-hidden="false"]')) return
		pending?.abort()
		const controller = new AbortController()
		pending = controller
		reader.setAttribute('aria-busy', 'true')
		try {
			const response = await fetch(location.href, {
				headers: { 'X-Liturgy-Revision': revision },
				signal: AbortSignal.any([controller.signal, AbortSignal.timeout(15000)])
			})
			if (!response.ok || response.headers.get('X-Liturgy-Revision') !== revision) throw new Error()
			const content = await response.text()
			if (controller.signal.aborted || revision !== revisionField.value) return
			const focus = document.activeElement.closest('[data-edit-token]')
			const sections = [...reader.querySelectorAll('[data-edit-token]')]
			const anchor = focus || sections.find(section =>
				section.getBoundingClientRect().bottom > pageWrapper.getBoundingClientRect().bottom)
			const top = anchor?.getBoundingClientRect().top
			reader.innerHTML = content
			stale.hidden = true
			reader.inert = false
			renderedRevision = revision
			document.querySelector("#save-feedback").textContent = "Saved"
			bindActions()
			document.dispatchEvent(new Event('liturgy-refreshed'))
			// Removing an optional reading leaves the following section in its place.
			const updated = [...reader.querySelectorAll('[data-edit-token]')]
			const next = anchor && (updated.find(section => section.dataset.editToken === anchor.dataset.editToken)
				|| updated[sections.indexOf(anchor)] || updated.at(-1))
			if (next) window.scrollBy(0, next.getBoundingClientRect().top - top)
			if (focus) {
				const target = next?.querySelector('.liturgy-heading button') || next?.querySelector('h3') || document.querySelector('#show-versions')
				if (target.matches('h3')) target.tabIndex = -1
				target.focus({preventScroll: true})
			}
		} catch {
			if (controller.signal.aborted) return
			stale.hidden = false
			reader.inert = true
			stale.querySelector('a').focus()
		} finally {
			if (pending === controller) {
				pending = null
				reader.removeAttribute('aria-busy')
			}
		}
	}

	bindActions()
	// A single dialog can save multiple fields. Repaint only after it closes.
	document.addEventListener('service-saved', refresh)
	const observer = new MutationObserver(refresh)
	for (const modal of document.querySelectorAll('.share-modal')) {
		observer.observe(modal, { attributes: true, attributeFilter: ['aria-hidden'] })
	}
})()

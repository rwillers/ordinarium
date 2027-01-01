(() => {
	const element = (tag, text, className = '') => {
		const node = document.createElement(tag)
		node.className = className
		node.textContent = text
		return node
	}

	// Populate the current picker, leaving validation, preview, revision
	// checks and undo to its existing save handler.
	function choose(root, item) {
		const modal = root.closest('.share-modal')
		let field
		if (root.dataset.library === 'custom') {
			const form = modal.querySelector('form')
			if (form.hasAttribute('aria-busy')) return
			const {title, text} = form.elements
			if ((title.value || text.value) && !confirm('Replace the current title and text with this selection?')) return
			title.value = item.title
			text.value = item.text
			field = text
		} else if (item.kind === 'reading') {
			const choice = modal.querySelector('[data-reading-choice]')
			choice.value = 'custom'
			choice.dispatchEvent(new Event('change', { bubbles: true }))
			field = modal.querySelector('[data-legacy-lesson-custom-input]')
			field.value = item.value
		} else {
			const proper = item.kind !== 'offertory_sentence'
			field = modal.querySelector(proper ? '[data-legacy-proper-select]' : '[data-legacy-offertory-select]')
			if (![...field.options].some(option => option.value === String(item.value))) {
				root.querySelector('[data-count]').textContent = 'That choice is no longer available.'
				return
			}
			if (proper) modal.querySelector('[name="service-option-proper-mode"][value="custom"]').click()
			field.value = item.value
		}
		root.open = false
		field.dispatchEvent(new Event('input', { bubbles: true }))
		field.dispatchEvent(new Event('change', { bubbles: true }))
		field.focus()
	}

	const calendarDate = new Intl.DateTimeFormat('en-US', { dateStyle: 'full', timeZone: 'UTC' })
	function displayDate(day) {
		if (!day) return 'Undated'
		// Interpret a calendar date without shifting it to the viewer's zone.
		const date = new Date(day + 'T00:00:00Z')
		return Number.isNaN(date.getTime()) ? day : calendarDate.format(date)
	}

	function result(root, item, status) {
		const row = document.createElement('details')
		const summary = document.createElement('summary')
		summary.append(element('span', item.title, 'library-title'))
		const origin = element('small', '', 'library-origin')
		origin.append(element('span', displayDate(item.date)), element('span', item.source), element('span', item.rite))
		summary.append(origin)
		const prefix = item.title + ' '
		const excerpt = item.excerpt.startsWith(prefix) ? item.excerpt.slice(prefix.length) : item.excerpt
		summary.append(element('small', excerpt, 'library-excerpt'))
		row.append(summary, element('p', item.text))
		const actions = element('div', '', 'library-tools')
		const star = element('button', '', 'plan-submit')
		star.type = 'button'
		const update = () => {
			star.textContent = item.favorite ? 'Remove favorite' : 'Add to favorites'
			star.setAttribute('aria-pressed', String(item.favorite))
		}
		update()
		star.addEventListener('click', async () => {
			star.disabled = true
			try {
				const response = await fetch(root.dataset.favoriteUrl, {
					method: 'POST',
					body: new URLSearchParams({
						csrf_token: document.querySelector('meta[name="csrf-token"]').content,
						service_id: item.service_id, token: item.token, fingerprint: item.fingerprint,
						favorite: item.favorite ? '0' : '1'
					})
				})
				const data = await response.json()
				if (!response.ok) throw new Error(data.error)
				item.favorite = data.favorite
				update()
				status.textContent = data.favorite ? 'Added to favorites.' : 'Removed from favorites.'
			} catch {
				status.textContent = 'Could not change this favorite. Search again to check the latest text.'
			} finally {
				star.disabled = false
			}
		})
		actions.append(star)
		if (root.dataset.library === 'all') {
			const link = element('a', 'View liturgy')
			link.href = item.url
			actions.append(link)
		} else {
			const use = element('button', 'Use this selection', 'plan-submit primary-action')
			use.type = 'button'
			use.addEventListener('click', () => choose(root, item))
			actions.append(use)
		}
		row.append(actions)
		return row
	}

	for (const root of document.querySelectorAll('[data-library]')) {
		const browse = root.querySelector('[data-browse]')
		const query = root.querySelector('[data-query]')
		const status = root.querySelector('[data-count]')
		const list = root.querySelector('[data-results]')
		const more = root.querySelector('[data-more]')
		let next = 0, pending
		async function search(reset = true) {
			pending?.abort()
			const controller = new AbortController()
			pending = controller
			if (reset) {
				next = 0
				list.replaceChildren()
			}
			const url = new URL(root.dataset.source, location.href)
			url.search = new URLSearchParams({mode: browse.value, kind: root.dataset.library, q: query.value.trim()})
			status.textContent = 'Looking through your services…'
			more.hidden = true
			const before = list.childElementCount
			try {
				// Skip empty pages in a bounded pass. Each server request
				// resolves at most four services, including their current propers.
				let pages = 0
				do {
					url.searchParams.set('offset', next)
					const response = await fetch(url, {signal: controller.signal})
					if (!response.ok) throw new Error()
					const data = await response.json()
					if (controller.signal.aborted) return
					next = data.next_offset
					for (const item of data.items) list.append(result(root, item, status))
				} while (next !== null && list.childElementCount === before && ++pages < 8)
				more.hidden = next === null
				const count = list.childElementCount
				status.textContent = count ? `${count} selection${count === 1 ? '' : 's'} shown.` :
					next !== null ? 'No matches yet. Search more services below.' :
					browse.value === 'favorites' ? 'No matching favorites. Browse recent or past services to add one.' : 'No matches found.'
				if (!reset) list.children[before]?.querySelector('summary').focus()
			} catch {
				if (!controller.signal.aborted) status.textContent = 'Could not load selections. Try searching again.'
			}
		}
		root.addEventListener('toggle', () => {
			if (!root.open) {
				pending?.abort()
			} else if (root.dataset.library === 'all' && browse.value === 'past' && !query.value && !list.childElementCount) {
				// Keep the service list nearby until the planner starts a search.
				status.textContent = 'Enter a phrase or choose Search to browse all texts.'
			} else {
				search()
			}
		})
		browse.addEventListener('change', () => search())
		query.addEventListener('input', () => {
			pending?.abort()
			more.hidden = true
			status.textContent = 'Press Enter or Search to update results.'
		})
		query.addEventListener('keydown', event => {
			if (event.key === 'Enter') { event.preventDefault(); search() }
		})
		more.addEventListener('click', () => search(false))
		root.querySelector('[data-search]').addEventListener('click', () => search())
		const modal = root.closest('.share-modal')
		if (modal) new MutationObserver(() => {
			root.open = false
			pending?.abort()
			list.replaceChildren()
			query.value = ''
			if (modal.id === 'service-option-modal') {
				const field = modal.querySelector('[data-legacy-type]')
				root.dataset.library = field?.dataset.properKey ||
					(field?.dataset.lessonKey ? 'reading' : field ? 'offertory_sentence' : '')
				root.hidden = !root.dataset.library
			}
		}).observe(modal, { attributes: true, attributeFilter: ['aria-hidden'] })
	}
})()

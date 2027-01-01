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
		if (root.dataset.library === 'custom' || root.hasAttribute('data-prayers')) {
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

	function prayerResult(root, item) {
		const row = document.createElement('details')
		const summary = document.createElement('summary')
		const author = item.collection.startsWith('parish-') ? item.author.replace(/\*$/, ' (adapted or abbreviated)') : item.author
		const credit = [author, item.source].filter(Boolean).join(' · ')
		const source = element('a', 'Read on Occasional Prayers')
		source.href = item.url
		source.setAttribute('aria-label', 'Read ' + item.title + ' on Occasional Prayers (opens in a new tab)')
		source.target = '_blank'
		source.rel = 'noopener noreferrer'
		summary.append(element('span', item.title, 'library-title'),
			element('small', credit, 'library-origin'),
			element('small', item.topic, 'prayer-access'))
		row.append(summary)
		const actions = element('div', '', 'library-tools')
		const choices = element('div', '', 'library-tools')
		// Alternate singular and plural forms belong together in the editable copy.
		const alternatives = item.text.includes('or *N.*, or *N.* and *N.*')
		const slots = alternatives ? [] : item.text.match(/\*N\.\*/g) || []
		// The Vigil's repeated responses all refer to the same person.
		const repeatedName = item.url.endsWith('/tec1979/105.html')
		const names = slots.slice(0, repeatedName ? 1 : slots.length).map((_, index) => {
			const name = document.createElement('input')
			const label = element('label', (slots.length > 1 && !repeatedName ? 'Name ' + (index + 1) : 'Name') + ' (optional)')
			name.maxLength = 80
			name.autocomplete = 'off'
			label.append(name)
			choices.append(label)
			return name
		})
		const pronouns = document.createElement('select')
		if (/\*(he|him|his|himself|brother|son)\*/.test(item.text)) {
			const label = element('label', 'Pronouns')
			pronouns.add(new Option('He / him', 'he'))
			pronouns.add(new Option('She / her', 'she'))
			label.append(pronouns)
			choices.append(label)
		}
		const preview = element('p')
		const use = element('button', 'Use this prayer', 'plan-submit primary-action')
		use.type = 'button'
		let body
		function refresh() {
			const forms = {he: 'she', him: 'her', his: 'her', himself: 'herself', brother: 'sister', son: 'daughter'}
			let index = 0
			body = item.text.replace(/\*(he|him|his|himself|brother|son)\*/g, (_, word) => pronouns.value === 'she' ? forms[word] : word)
				.replace(/ \\\[(and )?\*N\.\*\\\]|\*N\.\*/g, (marker, prefix) => {
					if (alternatives) return marker
					const person = names[repeatedName ? 0 : index++].value.trim()
					if (marker === '*N.*') return person || marker
					return person ? ' ' + (prefix || '') + person : ''
				})
			// Show only source emphasis. Never interpret a prayer or name as HTML.
			preview.replaceChildren()
			for (const part of body.replace(/\\([\[\]])/g, '$1').split(/(\*\*[^\n]*?\*\*|\*[^*\n]+\*)/g)) {
				if (part.startsWith('**') && part.endsWith('**')) preview.append(element('strong', part.slice(2,-2)))
				else if (part.startsWith('*') && part.endsWith('*')) preview.append(element('em', part.slice(1,-1)))
				else preview.append(part)
			}
		}
		choices.addEventListener('input', refresh)
		refresh()
		use.addEventListener('click', () => {
			const attribution = credit + ' · [Occasional Prayers](' + item.url + ')'
			choose(root, {title: item.title, text: body + '\n\n' + attribution})
		})
		if (choices.childElementCount) row.append(choices)
		row.append(preview)
		actions.append(use)
		actions.append(source)
		row.append(actions)
		return row
	}

	for (const root of document.querySelectorAll('[data-prayers]')) {
		const query = root.querySelector('[data-query]')
		const scope = root.querySelector('[data-scope]')
		const status = root.querySelector('[data-count]')
		const list = root.querySelector('[data-results]')
		const more = root.querySelector('[data-more]')
		const retry = root.querySelector('[data-retry]')
		let catalog, loading = false
		const normalize = text => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
		function search(append = false) {
			if (!catalog || !root.open) return
			const terms = normalize(query.value).trim().split(/\s+/)
			const results = catalog.filter(item => {
				if (scope.value !== 'all' && scope.value !== item.collection) return false
				const text = item.search
				return terms.every(term => text.includes(term))
			})
			if (!append) {
				list.replaceChildren()
				list.scrollTop = 0
			}
			const offset = list.childElementCount
			for (const item of results.slice(offset, offset + 12)) list.append(prayerResult(root, item))
			more.hidden = list.childElementCount >= results.length
			status.textContent = results.length ? results.length.toLocaleString('en-US') + (results.length === 1 ? ' prayer found' : ' prayers found') :
				'No matching prayers. Try a different word or show all prayers.'
			if (append) list.children[offset]?.querySelector('summary').focus()
		}
		async function load() {
			if (!root.open || loading) return
			if (catalog) return search()
			loading = true
			const retrying = document.activeElement === retry
			if (retrying) query.focus()
			retry.hidden = true
			status.textContent = 'Loading prayers…'
			try {
				const response = await fetch(root.dataset.prayers)
				if (!response.ok) throw new Error()
				const data = await response.json()
				if (!Array.isArray(data.items) || !data.items.length) throw new Error()
				catalog = data.items.map(item => ({
					...item,
					search: normalize([item.title, item.author, item.topic, item.source, data.collections[item.collection], item.text].join(' '))
				}))
				for (const [key, label] of Object.entries(data.collections)) {
					scope.add(new Option(label, key))
				}
				search()
			} catch {
				catalog = undefined
				status.textContent = 'Could not load Occasional Prayers. Your own text is still here.'
				retry.hidden = false
				if (retrying && document.activeElement === query && root.open) retry.focus()
			} finally {
				loading = false
			}
		}
		root.addEventListener('toggle', load)
		retry.addEventListener('click', load)
		query.addEventListener('input', () => search())
		scope.addEventListener('change', () => search())
		more.addEventListener('click', () => search(true))
		root.querySelector('[data-clear]').addEventListener('click', () => {
			query.value = ''
			scope.value = 'all'
			search()
			query.focus()
		})
		new MutationObserver(() => {
			root.open = false
			list.replaceChildren()
			query.value = ''
			scope.value = 'all'
		}).observe(root.closest('.share-modal'), {attributes: true, attributeFilter: ['aria-hidden']})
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

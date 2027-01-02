// Only server-confirmed previews can be applied. Never reuse a preview after
// a changed selection, a closed dialog or an ambiguous save response.
function createOrderReview(dialog, trigger, serviceUrl, saver, headers) {
	const find = selector => dialog.querySelector(selector)
	const content = find('[data-order-content]')
	const choices = find('fieldset')
	const status = find('[data-order-status]')
	const error = find('[data-order-error]')
	const apply = find('[data-order-apply]')
	const cancel = find('[data-order-cancel]')
	const reload = find('[data-order-reload]')
	const scroll = find('.order-scroll')
	const heading = find('h3')
	const undoHint = find('.order-actions span')
	let params, preview, applying = false
	let generation = 0

	function element(tag, value) {
		const item = document.createElement(tag)
		item.textContent = value
		return item
	}

	function show(result) {
		const included = find('[data-order-included]')
		const omitted = find('[data-order-omitted]')
		included.replaceChildren()
		omitted.replaceChildren()
		for (const row of result.rows) {
			const line = document.createElement('div')
			line.append(element('span', row.title))
			if (row.change) line.append(element('small', row.change))
			const item = document.createElement('li')
			item.append(line)
			const list = row.disabled ? omitted : included
			list.append(item)
		}
		omitted.parentElement.hidden = !omitted.children.length
		find('[data-order-notes]').replaceChildren(...result.notes.map(note => element('li', note)))
		error.replaceChildren(...result.blockers.map(message => element('p', message)))
		choices.hidden = result.preset !== '1662'
		for (const input of choices.elements) input.checked = input.value === result.ending
		status.textContent = result.changed || result.blockers.length ? '' : 'Your plan already uses this order.'
		content.hidden = false
		apply.disabled = !result.changed || !!result.blockers.length
		undoHint.hidden = apply.disabled
		if (!apply.disabled) preview = { ...params, ending: result.ending, stamp: result.stamp }
	}

	async function request(action, data) {
		const response = await fetch(serviceUrl + '/order-' + action, {
			method: 'POST',
			headers: {
				...headers, 'Content-Type': 'application/json', Accept: 'application/json',
				'X-Service-Revision': String(data.revision)
			},
			body: JSON.stringify(data), signal: AbortSignal.timeout(30000)
		}).catch(() => {
			throw new Error(action === 'apply'
				? 'Could not confirm the change. Reload the plan to check the current order.'
				: 'Could not load the preview. Check your connection and try again.')
		})
		const result = await response.json().catch(() => null)
		if (!response.ok || !result?.ok) {
			throw new Error(result?.error || (response.status === 409
				? 'Your plan has changed. Reload it before choosing an order.'
				: 'Check your connection and reload the plan.'))
		}
		return result
	}

	function failed(cause) {
		status.textContent = ''
		content.hidden = true
		undoHint.hidden = true
		error.textContent = cause.message
		apply.hidden = true
		reload.hidden = false
		scroll.scrollTop = 0
		reload.focus()
	}

	async function refresh(ending) {
		const ticket = ++generation
		preview = null
		error.replaceChildren()
		status.textContent = 'Preparing preview…'
		apply.disabled = true
		undoHint.hidden = true
		try {
			if (!await saver.flush()) {
				if (ticket === generation) dialog.close()
				return
			}
			if (ticket !== generation || !dialog.open) return
			params.revision = Number(document.querySelector('[data-history] [name=revision]').value)
			const result = await request('preview', { ...params, ending })
			if (ticket === generation && dialog.open) show(result)
		} catch (cause) {
			if (ticket === generation && dialog.open) failed(cause)
		}
	}

	choices.addEventListener('change', event => refresh(event.target.value))
	cancel.addEventListener('click', () => dialog.close())
	dialog.addEventListener('cancel', event => {
		if (applying) event.preventDefault()
	})
	dialog.addEventListener('close', () => {
		if (!dialog.open) {
			generation++
			trigger.focus()
		}
	})
	reload.addEventListener('click', () => location.reload())
	apply.addEventListener('click', async () => {
		if (!preview || applying) return
		applying = true
		choices.disabled = cancel.disabled = apply.disabled = true
		apply.textContent = 'Applying…'
		try {
			await request('apply', preview)
			location.reload()
		} catch (cause) {
			applying = false
			preview = null
			choices.disabled = cancel.disabled = false
			apply.textContent = 'Apply order'
			failed(cause)
		}
	})

	return preset => {
		params = { preset }
		heading.textContent = 'Review ' + trigger.selectedOptions[0].textContent
		find('[data-order-source]').hidden = preset !== '1662'
		content.hidden = reload.hidden = true
		apply.hidden = false
		dialog.showModal()
		scroll.scrollTop = 0
		refresh()
	}
}

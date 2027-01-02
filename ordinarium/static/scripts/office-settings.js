// Use Plan's serialized, revision-aware save queue for changes to the Daily Office.
function bindOfficePreviews() {
	const esv = document.querySelector('#office-settings').dataset.preview
	if (!esv) return
	const fields = document.querySelectorAll('[data-office-reading]')
	for (const field of fields) {
		const key = field.dataset.officeReading
		const option = readingChoices[key]?.[0]
		if (option?.id == null || option.preview_eligible === false) continue
		field.readingPatch = () => ({ lesson_key: key, appointment_id: option.id, portion: 'long' })
		const panel = createESVPreview(field, { esv, headers: csrfHeaders }, () => {
			document.documentElement.dataset.webRetired = 'true'
		})
		// Clear the earlier passage, including any pending request, before opening another.
		panel.addEventListener('click', () => {
			for (const other of fields) if (field !== other) other.clearPreview?.()
		}, true)
	}
}

bindOfficePreviews()
window.addEventListener('pagehide', () => {
	document.querySelectorAll('[data-office-reading]').forEach(field => field.clearPreview?.())
})

;(() => {
	const dialog = document.querySelector('#office-settings')
	const form = dialog.querySelector('form')
	const error = form.querySelector('[role=alert]')
	const fields = [...form.querySelectorAll('input, select')]
	let busy = false
	let initial

	function values() {
		return Object.fromEntries(fields.map(field => [field.name, field.value.trim()]))
	}

	function changes() {
		return Object.entries(values()).filter(([key, value]) => initial[key] !== value)
	}

	function refreshFields() {
		const current = values()
		const toggle = (key, visible) => {
			const field = form.elements.namedItem('office.' + key)
			if (field) field.closest('label').hidden = !visible
		}
		toggle('absolution', current['office.officiant'] === 'priest' && current['office.confession'] !== 'omit')
		toggle('distribution', current['office.lessons'] === 'two-year')
		toggle('pair', current['office.principal'] === 'yes' || current['office.holy_day'] === 'yes')
	}
	form.addEventListener('change', refreshFields)

	for (const trigger of document.querySelectorAll('[data-office-open]')) {
		trigger.addEventListener('click', () => {
			if (saver.conflict || document.querySelector('[data-history][aria-busy=true]')) return
			for (const field of fields) {
				field.value = serviceOptionValues[field.name] || field.options?.[0].value || ''
			}
			initial = values()
			refreshFields()
			error.textContent = ''
			for (const [index, group] of [...form.querySelectorAll('details')].entries()) {
				group.open = index === 0
			}
			dialog.showModal()
			form.querySelector('.office-groups').scrollTop = 0
		})
	}

	window.addEventListener('beforeunload', event => {
		if (dialog.open && changes().length) {
			event.preventDefault()
			event.returnValue = true
		}
	})
	dialog.addEventListener('cancel', event => {
		if (busy) event.preventDefault()
	})
	form.querySelector('[data-office-close]').addEventListener('click', () => dialog.close())

	form.addEventListener('submit', async event => {
		event.preventDefault()
		if (busy) return
		const patch = {}
		for (const [key, value] of changes()) {
			const first = form.elements.namedItem(key).options?.[0].value
			patch[key] = !value || value === first ? null : value
		}
		if (!Object.keys(patch).length) return dialog.close()
		error.textContent = ''
		busy = true
		form.inert = true
		form.setAttribute('aria-busy', 'true')
		try {
			if (!await saver.flush()) throw new Error('Save the other edits in your plan before changing these settings.')
			const response = await saver.write(form.action, {
				method: 'POST',
				headers: { ...csrfHeaders, 'Content-Type': 'application/json', Accept: 'application/json' },
				body: JSON.stringify({ option_values: patch })
			})
			const result = await response.json()
			if (!response.ok || !result.ok) throw new Error(result.error || 'Check your selections and try again.')
			dialog.close()
			location.reload()
		} catch (cause) {
			error.textContent = saver.conflict ? 'Another tab changed the plan. Close settings and reload the service.' :
				cause.message || 'Could not save your choices. Try again.'
		} finally {
			busy = false
			form.inert = false
			form.removeAttribute('aria-busy')
		}
	})
})()

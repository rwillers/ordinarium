(() => {
	const initialized = new WeakSet()
	const sizeKey = 'ordinarium.readingStep'
	const settingsKey = 'ordinarium.appearance'
	const defaults = {leading: 'normal', margins: 'normal', theme: 'system', rubrics: true, directions: true}

	// Offline readers are mounted after the shell has loaded its scripts.
	window.setupReadingSize = reader => {
		if (!reader || initialized.has(reader)) return
		initialized.add(reader)
		const tools = reader.querySelector('.reading-tools')
		const panel = reader.querySelector('[data-appearance-panel]')
		const [smaller, reset, larger] = tools?.querySelectorAll('button') || []
		const settings = {...defaults}
		let step = 0
		function unavailable() {
			if (panel) panel.querySelector('[data-settings-status]').textContent =
				'Appearance changes apply here, but this browser can’t remember them.'
		}
		try {
			step = Number(localStorage.getItem(sizeKey))
			if (!Number.isInteger(step)) step = 0
			const stored = panel && JSON.parse(localStorage.getItem(settingsKey))
			for (const field of panel?.querySelectorAll('[name]') || []) {
				const value = stored?.[field.name]
				if (field.type === 'checkbox' ? typeof value === 'boolean' :
					[...field.options].some(option => option.value === value)) {
					settings[field.name] = value
				}
			}
		} catch { unavailable() }

		function render(value, save = true) {
			step = Math.max(-2, Math.min(5, value))
			reader.style.setProperty('--reading-step', step)
			if (tools) {
				smaller.disabled = step === -2
				larger.disabled = step === 5
				reset.disabled = step === 0
			}
			if (panel) {
				reader.dataset.theme = settings.theme
				reader.dataset.margins = settings.margins
				reader.dataset.leading = settings.leading
				reader.classList.toggle('hide-rubrics', !settings.rubrics)
				reader.classList.toggle('hide-directions', !settings.directions)
				panel.querySelector('[data-smaller]').disabled = step === -2
				panel.querySelector('[data-larger]').disabled = step === 5
				panel.querySelector('output').textContent = step === 0 ? 'Standard' :
					'Text size ' + (step > 0 ? '+' : '') + step
				for (const field of panel.querySelectorAll('[name]')) {
					field[field.type === 'checkbox' ? 'checked' : 'value'] = settings[field.name]
				}
				reader.dispatchEvent(new Event('reader-resize'))
			}
			if (!save) return
			try {
				localStorage.setItem(sizeKey, String(step))
				if (panel) localStorage.setItem(settingsKey, JSON.stringify(settings))
			} catch { unavailable() }
		}

		if (tools) {
			smaller.addEventListener('click', () => render(step - 1))
			larger.addEventListener('click', () => render(step + 1))
			reset.addEventListener('click', () => render(0))
			tools.hidden = false
		}
		if (panel) {
			const open = reader.querySelector('[data-appearance]')
			open.addEventListener('click', () => {
				panel.showModal()
				panel.scrollTop = 0
			})
			panel.querySelector('[data-close-appearance]').addEventListener('click', () => panel.close())
			panel.querySelector('[data-smaller]').addEventListener('click', () => render(step - 1))
			panel.querySelector('[data-larger]').addEventListener('click', () => render(step + 1))
			panel.querySelector('[data-reset-appearance]').addEventListener('click', () => {
				Object.assign(settings, defaults)
				render(0)
			})
			panel.addEventListener('change', ({target}) => {
				settings[target.name] = target.type === 'checkbox' ? target.checked : target.value
				render(step)
			})
		}
		render(step, false)
	}
	window.setupReadingSize(document.querySelector('#text'))
})()

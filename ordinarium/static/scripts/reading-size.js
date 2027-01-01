(() => {
	const reader = document.querySelector('#text')
	const tools = reader?.querySelector('.reading-tools')
	if (!tools) return
	const [smaller, reset, larger] = tools.querySelectorAll('button')
	const key = 'ordinarium.readingStep'
	let step = 0
	try {
		step = Number(localStorage.getItem(key))
	} catch { /* Storage may be unavailable. */ }

	function render(value) {
		step = Number.isInteger(value) ? Math.max(-2, Math.min(5, value)) : 0
		reader.style.setProperty('--reading-step', step)
		smaller.disabled = step === -2
		larger.disabled = step === 5
		reset.disabled = step === 0
	}

	function resize(value) {
		render(value)
		try {
			localStorage.setItem(key, String(step))
		} catch { /* Continue with the current page. */ }
	}

	smaller.addEventListener('click', () => resize(step - 1))
	larger.addEventListener('click', () => resize(step + 1))
	reset.addEventListener('click', () => resize(0))
	render(step)
	tools.hidden = false
})()

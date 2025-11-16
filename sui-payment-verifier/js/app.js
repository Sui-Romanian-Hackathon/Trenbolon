document.addEventListener('DOMContentLoaded', function() {
    const addressInput = document.getElementById('address');
    const verifyBtn = document.getElementById('verifyBtn');
    const btnText = document.getElementById('btnText');
    const btnLoader = document.getElementById('btnLoader');
    const resultDiv = document.getElementById('result');
    const resultContent = document.getElementById('resultContent');

    verifyBtn.addEventListener('click', verifyPayment);

    addressInput.addEventListener('keypress', function(e) {
        if (e.key === 'Enter') {
            verifyPayment();
        }
    });

    async function verifyPayment() {
        const address = addressInput.value.trim();

        if (!address) {
            showError('Te rog introdu adresa ta SUI');
            return;
        }

        if (!address.startsWith('0x') || address.length < 10) {
            showError('Adresă SUI invalidă. Adresa trebuie să înceapă cu 0x');
            return;
        }

        setLoading(true);

        try {
            const response = await fetch(`${CONFIG.API_BASE_URL}/verify-payment`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    sender: address,
                    recipient: CONFIG.RECIPIENT_ADDRESS,
                    amount: CONFIG.REQUIRED_AMOUNT
                })
            });

            const data = await response.json();

            if (data.success) {
                showSuccess(data);
                setTimeout(() => {
                    window.location.href = CONFIG.REDIRECT_URL;
                }, 2000);
            } else {
                showError(data.message);
            }
        } catch (error) {
            console.error('Eroare:', error);
            showError('Eroare la comunicarea cu serverul. Verifică dacă serverul rulează.');
        } finally {
            setLoading(false);
        }
    }

    function setLoading(loading) {
        verifyBtn.disabled = loading;
        btnText.style.display = loading ? 'none' : 'inline';
        btnLoader.style.display = loading ? 'inline-block' : 'none';
        addressInput.disabled = loading;
    }

    function showSuccess(data) {
        resultDiv.style.display = 'block';
        resultDiv.className = 'result-container success';
        resultContent.innerHTML = `
            <div class="result-icon">✅</div>
            <h3>Plată Verificată!</h3>
            <p>Suma: <strong>${data.amount} SUI</strong></p>
            <p class="small">Digest: ${data.digest.substring(0, 20)}...</p>
            <p class="small">Timp: ${data.timestamp}</p>
            <p class="redirect-msg">Redirecționare în 2 secunde...</p>
        `;
    }

    function showError(message) {
        resultDiv.style.display = 'block';
        resultDiv.className = 'result-container error';
        resultContent.innerHTML = `
            <div class="result-icon">❌</div>
            <h3>Plată Negăsită</h3>
            <p>${message}</p>
            <p class="small">Verifică dacă:</p>
            <ul class="error-list">
                <li>Ești pe Testnet (nu Mainnet)</li>
                <li>Ai trimis exact ${CONFIG.REQUIRED_AMOUNT} SUI</li>
                <li>Ai așteptat 10-15 secunde după trimitere</li>
                <li>Adresa destinație este corectă</li>
            </ul>
        `;
    }

    fetch(`${CONFIG.API_BASE_URL}/config`)
        .then(response => response.json())
        .then(data => {
            console.log('Server config:', data);
        })
        .catch(error => {
            console.error('Nu s-a putut obține configurația:', error);
        });
});

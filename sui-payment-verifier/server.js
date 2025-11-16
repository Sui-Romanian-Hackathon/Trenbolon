const express = require('express');
const cors = require('cors');
const path = require('path');
const { SuiClient } = require('@mysten/sui/client');

const app = express();
const PORT = process.env.PORT || 3000;

app.use(cors());
app.use(express.json());

app.use((req, res, next) => {
    console.log(`${req.method} ${req.url}`);
    next();
});

app.use('/css', express.static(path.join(__dirname, 'css')));
app.use('/js', express.static(path.join(__dirname, 'js')));
app.use(express.static(__dirname));

const suiClient = new SuiClient({ 
    url: 'https://fullnode.testnet.sui.io:443'
});

const CONFIG = {
    RECIPIENT_ADDRESS: '0x668d389269d6b554b826e4d8e8df6895c21c289ac92401e6f64469254bb6f271',
    REQUIRED_AMOUNT: 0.05,
    AMOUNT_TOLERANCE: 0.0001,
    SUI_TO_MIST: 1000000000
};

function normalizeAddress(address) {
    if (!address.startsWith('0x')) {
        address = '0x' + address;
    }
    if (address.length < 66) {
        address = '0x' + address.slice(2).padStart(64, '0');
    }
    return address.toLowerCase();
}

function mistToSui(mist) {
    return Number(mist) / CONFIG.SUI_TO_MIST;
}

function isAmountValid(amount) {
    const difference = Math.abs(amount - CONFIG.REQUIRED_AMOUNT);
    return difference <= CONFIG.AMOUNT_TOLERANCE;
}

app.post('/api/verify-payment', async (req, res) => {
    try {
        const { sender, recipient, amount } = req.body;

        if (!sender || !recipient) {
            return res.status(400).json({
                success: false,
                message: 'Lipsesc parametri necesari (sender, recipient)'
            });
        }

        console.log(`Verificare plată pentru sender: ${sender}`);

        const normalizedSender = normalizeAddress(sender);
        const normalizedRecipient = normalizeAddress(recipient);

        console.log(`Adrese normalizate - Sender: ${normalizedSender}, Recipient: ${normalizedRecipient}`);

        const transactions = await suiClient.queryTransactionBlocks({
            filter: {
                FromAddress: normalizedSender
            },
            options: {
                showEffects: true,
                showInput: true,
                showEvents: true,
                showBalanceChanges: true
            },
            limit: 50
        });

        console.log(`Găsite ${transactions.data.length} tranzacții pentru sender`);

        for (const tx of transactions.data) {
            if (!tx.balanceChanges) continue;

            for (const change of tx.balanceChanges) {
                if (change.coinType === '0x2::sui::SUI' && 
                    normalizeAddress(change.owner.AddressOwner || change.owner) === normalizedRecipient &&
                    change.amount) {
                    
                    const amountInSui = mistToSui(Math.abs(change.amount));
                    
                    console.log(`Găsit transfer de ${amountInSui} SUI către ${normalizedRecipient}`);

                    if (isAmountValid(amountInSui)) {
                        return res.json({
                            success: true,
                            message: 'Plată verificată cu succes!',
                            amount: amountInSui.toFixed(2),
                            digest: tx.digest,
                            timestamp: new Date(Number(tx.timestampMs)).toLocaleString('ro-RO')
                        });
                    }
                }
            }
        }

        return res.json({
            success: false,
            message: `Nu s-a găsit o plată de ${CONFIG.REQUIRED_AMOUNT} SUI către adresa specificată. Verifică dacă ai trimis suma corectă pe Testnet.`
        });

    } catch (error) {
        console.error('Eroare la verificarea plății:', error);
        return res.status(500).json({
            success: false,
            message: 'Eroare la verificarea plății: ' + error.message
        });
    }
});

app.get('/api/config', (req, res) => {
    res.json({
        recipientAddress: CONFIG.RECIPIENT_ADDRESS,
        requiredAmount: CONFIG.REQUIRED_AMOUNT,
        network: 'testnet'
    });
});

app.get('/api/health', (req, res) => {
    res.json({ 
        status: 'OK', 
        network: 'testnet',
        timestamp: new Date().toISOString()
    });
});

app.get('/', (req, res) => {
    res.sendFile(path.join(__dirname, 'index.html'));
});

app.listen(PORT, () => {
    console.log(`\n🚀 Server pornit pe http://localhost:${PORT}`);
    console.log(`📡 Network: Testnet`);
    console.log(`💰 Suma necesară: ${CONFIG.REQUIRED_AMOUNT} SUI`);
    console.log(`📫 Adresă destinație: ${CONFIG.RECIPIENT_ADDRESS}`);
    console.log(`📁 Directorul de lucru: ${__dirname}\n`);
});

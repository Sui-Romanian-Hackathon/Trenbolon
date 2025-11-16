const CONFIG = {
    RECIPIENT_ADDRESS: '0x668d389269d6b554b826e4d8e8df6895c21c289ac92401e6f64469254bb6f271',
    REQUIRED_AMOUNT: 0.05,
    REDIRECT_URL: 'http://localhost:5000/',
    NETWORK: 'testnet',
    API_BASE_URL: 'http://localhost:3000/api'
};

if (typeof module !== 'undefined' && module.exports) {
    module.exports = CONFIG;
}

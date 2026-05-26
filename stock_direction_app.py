import streamlit as st
from stock_direction_analyzer import analyze_stock

st.set_page_config(page_title='Stock Direction Analyzer', layout='centered')
st.title('Stock Direction Analyzer')

symbol = st.text_input('Symbol', 'NSE:RELIANCE')

if st.button('Analyze'):
    res = analyze_stock(symbol)
    if 'error' in res and res['error']:
        st.error(res['error'])
    else:
        st.subheader(res.get('symbol', symbol))
        st.write('Source:', res.get('source'))
        st.metric('Last Price', f"{res.get('last_price', 0):.2f}" if isinstance(res.get('last_price'), (int, float)) else str(res.get('last_price')))
        if 'short_bias' in res:
            c1, c2, c3 = st.columns(3)
            c1.metric('Short Bias', res.get('short_bias'))
            c2.metric('Long Bias', res.get('long_bias'))
            c3.metric('Confidence', f"{res.get('confidence', 0)}/5")
            st.write('Support:', res.get('support'))
            st.write('Resistance:', res.get('resistance'))
            st.write('Recommendation:', res.get('recommendation'))
        st.json(res)

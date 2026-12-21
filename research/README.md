# Laboratório XVITOR TRADE AI V2.2

Esta pasta é um laboratório separado da aplicação em produção. O backtester não envia ordens, não acessa corretoras e não altera o estado salvo no Supabase.

## Dados necessários

Arquivo CSV com candles de 5 minutos e estas colunas:

`timestamp,symbol,open,high,low,close,volume`

Use dados históricos reais, ordenados por horário. Evite misturar candles de períodos diferentes ou dados incompletos.

## Executar

```bash
python research/backtest_v22.py caminho/para/candles.csv
```

O teste aplica custos estimados em cada lado da operação (taxa de 0,1% e slippage assumido de 0,05%), compra virtual de R$ 50, stop de 2%, alvo de 3%, pausa de 12 candles e saída por tempo após 48 candles.

A entrada usa apenas candles já fechados: EMA 12 acima da EMA 36, preço acima da EMA 12, momentum de 3 candles entre 0,1% e 1,2%, RSI entre 50 e 68 e volume pelo menos 5% acima da média anterior de 19 candles. A execução simulada ocorre na abertura do candle seguinte.

Se stop e alvo forem tocados no mesmo candle, o teste considera o stop primeiro, uma hipótese conservadora.

## Limitações importantes

- O resultado depende da qualidade e da abrangência dos dados.
- O modelo não reproduz perfeitamente spread, liquidez, latência, falhas de API ou impacto de mercado.
- Testar parâmetros repetidamente no mesmo período pode causar sobreajuste. Separe dados de desenvolvimento e validação fora da amostra.
- Compare com a estratégia V2.1 usando exatamente os mesmos candles e custos.
- Não conecte esta estratégia à execução real só porque um backtest ficou positivo. Exija validação em período não usado no desenvolvimento e depois paper trading prolongado.

A meta de R$ 2/dia é uma referência de estudo, não uma garantia ou critério para aumentar risco.

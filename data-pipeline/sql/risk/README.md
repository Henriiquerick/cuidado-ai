# Risk Engine v0 — consultas auxiliares

SQL SQLite, executado em memória pelo runner Python; não cria banco persistente nem integra serviços externos.

```powershell
data-pipeline/.venv-spatial/Scripts/python.exe data-pipeline/src/risk/run_v0.py
```

`00_events.sql` define a tabela temporária da conexão. O runner a preenche com os eventos espaciais r9 conciliados com os canônicos. `parent_r8` é sempre `h3.cell_to_parent(h3_r9, 8)`; não há r8 direto. Datas são ISO `YYYY-MM-DD`.

O campo `split` é definido conforme `src/risk/config_v0.json`:

- `train`: ocorrência no treino e registro completo, não anterior à ocorrência e até o fim do treino.
- `train_late_registration`: ocorrência no treino, mas algum registro após o corte.
- `train_missing_registration`: data de registro ausente ou parcialmente ausente.
- `train_inconsistent_registration`: maior data de registro anterior à ocorrência.
- `validation`: ocorrência na janela de validação.
- `outside_windows` ou `unknown_occurrence_date`: fora da análise principal.

| Consulta | Finalidade |
| --- | --- |
| 01_population.sql | Reconciliar população por split e limites de datas |
| 02_future_cells.sql | Contagens futuras por categoria e nível; reconciliadas com a avaliação Python |
| 03_precision.sql | Contagens EXACT, PERIOD_ONLY e UNKNOWN separadas |
| 04_train_audit.sql | Exigir zero violações de janela e disponibilidade do registro |

Para a consulta 04, vincule `:train_start`, `:train_end`, `:validation_start` e `:validation_end` à configuração versionada. As consultas 01–04 são somente leitura. A tabela `events` inclui o conjunto completo para auditoria; **não é uma entrada permitida para ajuste do modelo**. `fit_model` recebe somente os eventos `train` e rejeita violações de janela.

As funções matemáticas e a avaliação estão em `src/risk/`, com testes artificiais. Índices e ranks são calculados em Python; as consultas SQL são verificações auxiliares independentes. A ausência de leakage computacional não reconstrói versões históricas dos BOs nem torna intocada uma janela já explorada na Sprint 1.5.

As saídas permanecem em `data/processed/risk/v0/`, ignoradas pelo Git. Não publicar células, eventos individuais ou rankings de locais a partir destes diagnósticos.

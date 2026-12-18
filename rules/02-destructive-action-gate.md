# Rule 02 — Fail-Closed Destructive Gate (EN + PT-BR)

Inspect target labels and DOM text before invoking clicks or form submissions. Block any destructive or external-side-effect action (`delete`, `remove`, `excluir`, `apagar`, `send`, `enviar`, `pay`, `pagar`, `publish`, `publicar`, `deploy`, `purchase`, `comprar`) unless explicitly authorized for the current task/sandbox. Missing confirmation always fails closed.

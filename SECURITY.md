# Política de seguridad

## Versiones soportadas

Solo la última línea de versiones estable recibe correcciones de seguridad.

| Versión            | Soportada |
| ------------------ | --------- |
| 1.6.x (última)     | Sí        |
| anteriores a 1.6   | No        |

## Reportar una vulnerabilidad

**No publiques el fallo en un issue público.**

El canal preferido es el reporte privado de vulnerabilidades de GitHub:

1. Abre el repositorio `h73212653-code/syn` en GitHub.
2. Ve a la pestaña **Security**.
3. Pulsa **Report a vulnerability** (private vulnerability reporting).

Si esa opción no está disponible, contacta con el maintainer mediante un issue privado del repositorio.

## Releases oficiales y verificación

Las releases oficiales se publican únicamente en:

<https://github.com/h73212653-code/syn/releases>

Cada release incluye un fichero `SHA256SUMS.txt`. Verifica las descargas antes de instalarlas:

```bash
sha256sum -c SHA256SUMS.txt
```

Instala siempre desde el repositorio oficial `h73212653-code/syn`. Evita copias o forks no oficiales.

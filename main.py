from abv_bm.core import OriginalABVBM, ImprovedABVBM

def main():
    datos = {
        "TX-001": "Compra de producto A",
        "TX-002": "Compra de producto B",
        "TX-003": "Transferencia de fondos",
        "TX-004": "Registro de usuario",
    }

    original = OriginalABVBM(datos)
    mejorado = ImprovedABVBM(datos, batch_size=2)

    print("=== ABV-BM ORIGINAL ===")
    for clave in ("TX-001", "TX-999"):
        resultado = original.query(clave)
        print(clave, "->", resultado.status, resultado.value or "")

    print("\n=== ABV-BM MEJORADO POR LOTES ===")
    for clave in ("TX-001", "TX-999"):
        resultado = mejorado.query(clave)
        print(clave, "->", resultado.status, resultado.value or "")

if __name__ == "__main__":
    main()

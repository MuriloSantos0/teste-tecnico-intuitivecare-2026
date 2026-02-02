from src.step1_ingestao import main as step1_main
from src.step2_agregar_eventos_sinistros import main as step2_main
from src.step3_consolidar_csv_final import main as step3_main
from src.step4_validar_enriquecer import main as step4_main
from src.step5_agregar_despesas import main as step5_main



def main():
    print("\n==============================")
    print("ETAPA 1 - INGESTÃO (download/extrair)")
    print("==============================")
    step1_main()

    print("\n==============================")
    print("ETAPA 2 - AGREGAÇÃO (eventos/sinistros)")
    print("==============================")
    step2_main()

    print("\n==============================")
    print("ETAPA 3 - CONSOLIDAÇÃO (cadastro + inconsistências + zip)")
    print("==============================")
    step3_main()

    print("\n==============================")
    print("ETAPA 4 - VALIDAÇÃO + ENRIQUECIMENTO (CADOP por CNPJ)")
    print("==============================")
    step4_main()

    print("\n==============================")
    print("ETAPA 5 - AGREGAÇÃO + ZIP FINAL")
    print("==============================")
    step5_main()


    print("\n✅ PIPELINE FINALIZADO COM SUCESSO!")


if __name__ == "__main__":
    main()

"""Converte a exportação do Webflow da edição #76 para o formato das edições anteriores.

    python scripts/webflow76.py

Lê a exportação intacta em 76/_webflow/ e grava as páginas em 76/. Quando o
design reexportar: substitua o conteúdo de 76/_webflow/ pelo zip novo e rode de
novo (76/videos/ e os js baixados do CDN em 76/js/ são mantidos).

- CSS do Webflow forçado para o layout de celular: as @media (max-width) são
  desembrulhadas no lugar (mantendo a ordem da cascata) e as (min-width) saem.
  Assim a coluna de 402px do desktop fica idêntica à página original vista a
  402px. Abaixo de 402px o conteúdo é fluido (como o Webflow foi feito).
- vw vira min(vw, px de uma janela de 402px); o sizes das imagens idem.
- Cabeçalho (rv-cab) e rodapé (rv-rod) do Webflow saem; entram o HEAD e o
  RODAPÉ da #75 (cores e logos da #75), a casca do desktop (shell_sync) e o GTM.
- Vídeos, poster e scripts do CDN do Webflow apontam para os arquivos locais.
"""
import re, sys, json, shutil, pathlib, importlib.util
from html import escape

RAIZ = pathlib.Path(__file__).resolve().parent.parent
DEST = RAIZ / "76"
RAW = DEST / "_webflow"
V = "76-29"
COL = 402

spec = importlib.util.spec_from_file_location("shell_sync", RAIZ / "scripts/shell_sync.py")
shell_sync = importlib.util.module_from_spec(spec); spec.loader.exec_module(shell_sync)

# ---------------------------------------------------------------- páginas
# arquivo -> (rótulo ativo no menu, cor da faixa do HEAD, logo, estilo extra do logo)
LOGO = "../assets/imgLogoHead.svg"
PAGINAS = {
    "index.html": ("CAPA", "#000", LOGO, ""),
    "principal-poder-de-compra-2027.html": ("PRINCIPAL", "#004696", LOGO, ""),
    "gestao-o-que-faz-um-funcionario-ficar.html": ("GESTÃO", "#f0051e", LOGO, ""),
    "mkt-digital-influenciador-no-restaurante.html": ("MKT DIGITAL", "#ff7300", "images/head/logo-head-mkt.svg", ""),
    "produto-reinventar-salgado.html": ("PRODUTO", "#ffaa00", "images/head/logo-head-produto.png", "object-fit:contain"),
    "consumidor-alimentos-funcionais-exigem-rigor.html": ("CONSUMIDOR", "#ffdc00", "images/head/logo-head-consumidor.svg", "mix-blend-mode:multiply"),
    "delivery-quando-a-embalagem-vira-experiencia.html": ("DELIVERY", "#532f82", LOGO, ""),
    "novo-negocio-comodato-cuidados-antes-de-aceitar.html": ("NOVO NEGÓCIO", "#b40082", LOGO, ""),
    "academia-ideias-que-transformam.html": ("ACADEMIA ASSAÍ", "#ff5564", "images/head/logo-head-academia.svg", ""),
    "noticias-como-escolher-maquininha-de-cartao.html": ("NOTÍCIAS DO ASSAÍ", "#0082c8", LOGO, ""),
    "noticias-corridas-de-rua-bons-negocios.html": ("NOTÍCIAS DO ASSAÍ", "#0082c8", LOGO, ""),
}
LOGOS_75 = {  # cópia dos logos próprios da #75
    "logo-head-mkt.svg": "75/assets/mkt/logo-head.svg",
    "logo-head-produto.png": "75/assets/produto/logo-head.png",
    "logo-head-consumidor.svg": "75/assets/consumidor/logo-head.svg",
    "logo-head-academia.svg": "75/assets/academia/logo-head.svg",
}
# ajustes de layout pedidos na aprovação, por página (entram depois de todo o CSS da página)
AJUSTES = {
    # vídeo da cozinha: o Webflow (24/11) desceu o vídeo 20px no celular "para o arco não
    # cobrir as cabeças", e a borda de cima ficou reta sob a curva. A moldura oval desce os
    # mesmos 20px e o vídeo volta ao topo dela: mesmo lugar e quadro, borda seguindo o arco.
    "principal-poder-de-compra-2027.html":
        ".rv-pi-arco .rv-pi-foto { top: calc(19.87% + 20px); }\n"
        ".rv-pi-arco .rv-ilustra-video, .rv-pi-arco .rv-pi-img { top: 0 !important; }\n"
        ".rv-bloco.is-fim { padding-bottom: 30px; }",
}

# publicidade (fora do Webflow), arquivos em 76/banners/. Por página, uma lista de
# (onde, âncora, html):
#   "depois" / "antes"            âncora = trecho da tag de abertura de uma <section> (a 1ª que o contém)
#   "depois-de-texto" / "antes-de-texto"   âncora = texto; vale a <section> mais interna que o contém
#   "antes-da-tag"                âncora = trecho de uma tag qualquer (a 1ª), p.ex. <figure class="rv-figura">
# Cada anúncio, ou conjunto de anúncios sorteados, leva a etiqueta "Publicidade" (exigência legal).
# Imagem: largura da coluna; vídeo: story 9:16 de 402px, mudo, em loop, só toca quando aparece.
def anuncio(marca, corpo, extra="", attr=""):
    return (f"<!-- ============ PUBLICIDADE — {marca} (fora do Webflow) ============ -->\n"
            f'      <figure class="rv76-pub{extra}"{attr}><p class="rv76-pub-rot">Publicidade</p>{corpo}</figure>')


def anuncio_img(marca, itens, dentro=False, grade=False):
    """itens: [(arquivo, alt, largura, altura), ...]. Com mais de um, o JS sorteia um por visita
    (o HTML já traz o primeiro, que aparece sem JavaScript). dentro: no meio da coluna de texto;
    grade: linha inteira da grade de cards da capa."""
    a, alt, w, h = itens[0]
    img = f'<img src="banners/{a}?v={V}" alt="{escape(alt)}" width="{w}" height="{h}" loading="lazy">'
    attr = ""
    if len(itens) > 1:
        lista = [[f"banners/{x[0]}?v={V}", x[1], x[2], x[3]] for x in itens]
        attr = ' data-rv76-random="' + escape(json.dumps(lista, ensure_ascii=False), quote=True) + '"'
    return anuncio(marca, img, " rv76-pub--dentro" if dentro else " rv76-pub--grade" if grade else "", attr)


def anuncio_carrossel(marca, nome, itens):
    """Carrossel padrão da revista (o da #75): 73/js/ad-carousel.js. 1 slide por vez, bolinhas,
    arraste com mouse e troca automática a cada 4,5 s enquanto aparece na tela.
    itens: [(arquivo, alt, largura, altura), ...] — a razão do 1º slide vira --rv76-car-ratio."""
    w0, h0 = itens[0][2], itens[0][3]
    slides = "".join(
        f'<div class="rv76-car-slide" data-ad-slide><img src="banners/{a}?v={V}" alt="{escape(alt)}" '
        f'width="{w}" height="{h}" loading="lazy"></div>' for a, alt, w, h in itens)
    ativo = ' class="is-active" aria-current="true"'
    pontos = "".join(
        f'<button type="button"{ativo if i == 0 else ""} '
        f'data-ad-dot="{i}" aria-label="Slide {i + 1} de {len(itens)}"></button>' for i in range(len(itens)))
    return (f"<!-- ============ PUBLICIDADE — {marca} (fora do Webflow) ============ -->\n"
            f'      <div class="rv76-pub rv76-car" data-ad-carousel style="--rv76-car-ratio:{w0}/{h0}" '
            f'aria-label="Publicidade {escape(nome)}">'
            f'<p class="rv76-pub-rot">Publicidade</p>'
            f'<div class="rv76-car-trilho" data-ad-track tabindex="0">{slides}</div>'
            f'<div class="rv76-car-pontos" role="tablist" aria-label="Slides da publicidade">{pontos}</div></div>')


def anuncio_video(marca, itens):
    """itens: [(arquivo, alt), ...]. Com mais de um, o JS sorteia um por visita
    (o HTML já traz o primeiro, que aparece sem JavaScript). Story 9:16, 720×1280."""
    a, alt = itens[0]
    video = (f'<video src="banners/{a}?v={V}" width="720" height="1280" muted loop '
             f'playsinline preload="metadata" aria-label="{escape(alt)}"></video>')
    attr = ""
    if len(itens) > 1:
        lista = [[f"banners/{x[0]}?v={V}", x[1]] for x in itens]
        attr = ' data-rv76-random="' + escape(json.dumps(lista, ensure_ascii=False), quote=True) + '"'
    return anuncio(marca, video, "", attr)


# Capa: cards cuja imagem de fundo é trocada por vídeo (mudo, em loop, só toca visível). Chave = classe
# que identifica o card; valor = arquivo em 76/banners/. Sem o vídeo, a imagem do Webflow continua lá.
CARDS_VIDEO = {
    "index.html": {
        "cp-consumidor": "home-consumidor.mp4",
        "cp-produto": "home-produto.mp4",
        "is-cp-n2": "home-noticias-corrida.mp4",
    },
}

# Capa: o vídeo do hero (PRINCIPAL) é este, com som; o botão de som é o da #75 (75/assets/mkt/)
HERO_VIDEO = {"index.html": "home-principal3.mp4"}

ANUNCIOS = {
    "index.html": [
        ("antes-da-tag", '<a href="mkt-digital-influenciador-no-restaurante.html"',
         anuncio_img("BANNER ORAL-B (CAPA)", [("home-oralb2.gif", "Publicidade Oral-B: Tá brilhante, tô confiante! "
                     "Creme dental Oral-B 3D White Carvão e escovas Oral-B 3D White", 375, 250)], grade=True)),
    ],
    "principal-poder-de-compra-2027.html": [
        ("depois", 'aria-label="Endividamento das famílias"',
         anuncio_carrossel("CARROSSEL LACTALIS (NESTLÉ ZERO)", "Nestlé Zero", [
             ("lactalis-1.png", "Publicidade Nestlé Zero, da Lactalis: iogurte Nestlé Zero sabor ameixa, com 0% "
              "de açúcar adicionado, 0% de gorduras totais e 0% de lactose. É mais que zero. É Nestlé zero.", 375, 391),
             ("lactalis-2.png", "Publicidade Nestlé Zero, da Lactalis: iogurte Nestlé Zero sabor morango, com 0% "
              "de açúcar adicionado, 0% de gorduras totais e 0% de lactose. É mais que zero. É Nestlé zero.", 375, 391),
             ("lactalis-3.png", "Publicidade Nestlé Zero, da Lactalis: iogurte Nestlé Zero batido, com 0% de "
              "açúcar adicionado, 0% de gorduras totais e 0% de lactose. É mais que zero. É Nestlé zero.", 375, 391),
             ("lactalis-4.png", "Publicidade Nestlé Zero, da Lactalis: os três iogurtes Nestlé Zero, de ameixa, "
              "morango e batido, com 0% de açúcar adicionado, 0% de gorduras totais e 0% de lactose. "
              "É mais que zero. É Nestlé zero.", 375, 391)])),
        # final da matéria, antes do rodapé (depois do último bloco is-fim)
        ("depois", 'class="rv-bloco is-fim"',
         anuncio_carrossel("CARROSSEL NIVEA", "Nivea", [
             ("nivea-1.png", "Publicidade Nivea: mulher sorrindo ao ar livre. Temporada de hidratação.", 391, 375),
             ("nivea-2.png", "Publicidade Nivea: Sinta na pele o cuidado de Nivea. Temporada de hidratação.", 391, 375),
             ("nivea-3.png", "Publicidade Nivea: loções Milk e Beleza Radiante, 400 ml. 72h com ainda mais "
              "hidratação.", 391, 375)])),
    ],
    "gestao-o-que-faz-um-funcionario-ficar.html": [
        ("depois-de-texto", 'class="rv-coluna is-texto"',
         anuncio_video("STORY TAKIS (BIMBO)", [
             ("gestao-bimbo.mp4", "Publicidade Takis: Se joga na intensidade. Encontre Takis no Assaí! "
              "Pacote de Takis Intense Nacho sobre fundo colorido.")])),
        # entre a fonte Michael Page (fim do bloco 69%) e o "Ponto 2 de 6"
        ("antes", 'data-ponto-faixa="2"',
         anuncio_carrossel("CARROSSEL ALKLIN", "Alklin", [
             ("alklin-1.jpg", "Publicidade Alklin: Soluções que trazem praticidade na sua limpeza! "
              "Panotek, pano reutilizável — 1 rolo com 40 panos.", 815, 781),
             ("alklin-2.jpg", "Publicidade Alklin: Soluções que trazem praticidade na sua limpeza! "
              "Brilhex, esponja multiuso — leve 4 pague 3.", 815, 781),
             ("alklin-3.jpg", "Publicidade Alklin: Soluções que trazem praticidade na sua limpeza! "
              "Vassoura alklin para uso dentro e fora.", 815, 781)])),
    ],
    "produto-reinventar-salgado.html": [
        # sorteio Maturatta / Pantene, depois do 1º rv-bloco (título e autor)
        ("depois", 'class="rv-bloco"',
         anuncio_video("STORIES MATURATTA / PANTENE (SORTEIO)", [
             ("produto-jbs.mp4", "Publicidade Maturatta Friboi: Antes da grelha acender, os preparativos já "
              "começaram. Antecipe as compras. Cortes de carne na grelha e embalagens de produtos Maturatta."),
             ("pantene.mp4", "Publicidade Pantene: máscara e leave-in Pantene em embalagens douradas.")])),
    ],
    "academia-ideias-que-transformam.html": [
        ("depois", 'class="rv-lead-bloco"',
         anuncio_img("BANNERS ACADEMIA (SORTEIO)", [
             ("academia-itabom.png", "Publicidade Itabom: linhas completas para preparos rápidos e receitas "
              "especiais.", 375, 391),
             ("academia-kim.png", "Publicidade Kim Nobre: pães macios por dentro, irresistíveis por inteiro. "
              "Experimente as versões original e integral.", 375, 391),
             ("academia-santamaria.png", "Publicidade Esfrelux, da Santa Maria: a escolha inteligente para quem "
              "vive em ritmo acelerado. Experimente agora!", 375, 391),
             ("academia-davene.png", "Publicidade Davene Lafiore: Transforme o banho em um momento de "
              "autocuidado. Sabonetes veganos flor de erva-doce, lavanda e baunilha.", 375, 391)])),
    ],
    "novo-negocio-comodato-cuidados-antes-de-aceitar.html": [
        ("depois", 'class="rv-bloco is-editoria"',
         anuncio_img("BANNERS NOVO NEGÓCIO (SORTEIO)", [
             ("novonegocio-engetech.png", "Publicidade Engetech: tem um Dover-Roll ideal para cada necessidade, "
              "o melhor saco para lixo do Brasil. Você encontra no Assaí!", 391, 375),
             ("novonegocio-goldenplast.png", "Publicidade Goldenplast: talheres Linha Master. Qualidade e "
              "resistência para o seu dia a dia! Disponível na rede Assaí Atacadista.", 375, 391),
             ("novonegocio-haleaon.png", "Publicidade Sensodyne: o cuidado da sensibilidade começa hoje. "
              "Embalagens do creme dental Sensodyne.", 391, 375),
             ("novonegocio-cepera.jpg", "Publicidade Cepêra: Vai com Brasil. Molhos de pimenta Extra Forte, "
              "Sriracha e Sweet Chilli, 170 ml.", 375, 391)])),
    ],
    "mkt-digital-influenciador-no-restaurante.html": [
        # sorteio Aurora / Dove, logo acima de "Quem avalia é o cliente"
        ("antes", 'aria-labelledby="mkt-cliente"',
         anuncio_video("STORIES AURORA / DOVE (SORTEIO)", [
             ("mkt-aurora.mp4", "Publicidade Aurora: Se tem Aurora, só melhora. Pessoas provam linguiças e "
              "empanados de frango da Aurora; embalagens dos produtos aparecem no fim."),
             ("dove.mp4", "Publicidade Dove: Novo. Cachos esculturais — cachos 100% restaurados por dentro, "
              "mais definidos por fora. Linha Dove Cachos Esculturais no Assaí Atacadista.")])),
    ],
    "consumidor-alimentos-funcionais-exigem-rigor.html": [
        # sorteio OMO / Dove (Unilever), depois do 1º rv-bloco
        ("depois", 'class="rv-bloco"',
         anuncio_video("STORIES OMO / UNILEVER (SORTEIO)", [
             ("consumior-unilever.mp4", "Publicidade OMO: lavagem perfeita, agora é OMO Todo Ciclo. "
              "Caixa do sabão em pó OMO Todo Ciclo."),
             ("unilever.mp4", "Publicidade Dove (Unilever): Novo. Cachos esculturais — cachos 100% "
              "restaurados por dentro, mais definidos por fora. Linha Dove Cachos Esculturais no Assaí.")])),
        # logo abaixo da legenda do Sérgio Moscoso (antes dos passos "Antes de aderir à onda")
        ("antes-da-tag", '<div class="rv-cs-passos">',
         anuncio_carrossel("CARROSSEL POLENGUINHO", "Polenguinho", [
             ("polenghi-1.png", "Publicidade Polenguinho: Arraste pro lado e veja o queijinho que toda "
              "fominha adora. Logo Polenguinho e Assaí Atacadista.", 391, 375),
             ("polenghi-2.png", "Publicidade Polenguinho: Cremoso. Caixas de Polenguinho sabor original, "
              "leve 24 pague 20. Disponível no Assaí Atacadista.", 391, 375),
             ("polenghi-3.png", "Publicidade Polenguinho: personagem do Polenguinho com porção de queijo "
              "processado UHT 17 g. Disponível no Assaí Atacadista.", 391, 375)])),
    ],
    "delivery-quando-a-embalagem-vira-experiencia.html": [
        ("antes-da-tag", '<figure class="rv-figura">',
         anuncio_img("BANNERS DELIVERY (SORTEIO)", [
             ("delivery-celeste.jpg", "Publicidade Celeste: mega pano de microfibra super absorvente, mega panão "
              "nas lojas Assaí!", 375, 391),
             ("delivery-flora.png", "Publicidade Carmim Reguengos, da Casa Flora: Olaria tem uma opção para cada "
              "gosto. Duas garrafas de vinho Olaria. Beba com moderação.", 391, 375),
             ("delivery-johnson.jpg", "Publicidade Glade, da SC Johnson: casa de novela? Chá Branco nela. "
              "Aromatizadores Glade Chá Branco.", 391, 375),
             ("delivery-brspice.png", "Publicidade BR Spices: Cozinha criativa. Sal rosa do Himalaia fino, "
              "+ de 30 minerais essenciais. Embalagens e moedor BR Spices.", 815, 782),
             ("delivery-albany.png", "Publicidade Albany: Celebre seu banho. Sabonetes Albany Men, Perfume e "
              "Natureza, Hidratação e Gelato. Dermatologicamente testado.", 375, 391)], dentro=True)),
    ],
    "noticias-como-escolher-maquininha-de-cartao.html": [
        ("antes-de-texto", "Quanto custa uma maquininha de cartão?",
         anuncio_img("BANNERS NOTÍCIAS MAQUININHA (SORTEIO)", [
             ("noticias-3coracoes.png", "Publicidade 3corações: escolhas especiais para a sua primavera. "
              "Cafés 3corações sobre pedestais com flores.", 391, 375),
             # mesma arte Davene da ACADEMIA
             ("academia-davene.png", "Publicidade Davene Lafiore: Transforme o banho em um momento de "
              "autocuidado. Sabonetes veganos flor de erva-doce, lavanda e baunilha.", 375, 391),
             ("minuano.png", "Publicidade Minuano: detergente líquido. Frascos Minuano e homem lavando "
              "louça; pratos limpos empilhados.", 371, 395)])),
        ("antes", 'aria-label="Taxa média e simulador de uma venda de R$ 100"',
         anuncio_video("STORY PASSAÍ", [
             ("passai2.mp4", "Publicidade cartão Passaí: sua compra mais barata, pague preço de atacado a "
              "partir da 1ª unidade. Casal sorridente mostra o cartão Passaí Visa Gold, do Itaú.")])),
    ],
}

# frases tiradas do texto a pedido do cliente (pedido -> trecho exato, com o espaço que a antecede);
# cada trecho tem de aparecer uma vez na página, senão a conversão para
# (o export v2, de 27/11, já veio com o texto de corridas reescrito pelo cliente, sem a frase dos "3 mil
# corredores" que saía daqui)
REMOVER_TRECHOS = {}

# seções que o Webflow exporta com o aria-label de outra seção: o nome passa a ser o intertítulo da
# própria seção (página -> intertítulos). Cada um tem de aparecer uma vez, senão a conversão para.
ROTULOS_SECOES = {
    "noticias-corridas-de-rua-bons-negocios.html": [
        "Encontrou uma corrida de rua na sua região?",
        "E se não puder vender dentro do evento?",
    ],
}

# imagens trocadas a pedido do cliente (página -> [(src do Webflow, src novo, alt novo)]). O arquivo novo
# mora em 76/images/, fora da exportação (a cópia do export por cima da 76/ não apaga o que já está lá).
TROCAR_IMAGENS = {
    "noticias-corridas-de-rua-bons-negocios.html": [
        ("images/noticias76-corridas-oportunidades.png", "images/corrida2.jpeg",
         "Vista aérea da largada de uma Corrida Assaí no estacionamento de uma loja Assaí Atacadista, "
         "com centenas de corredores de camiseta azul."),
    ],
}

# link dos botões "Acesse o curso" da ACADEMIA (informado pelo cliente em 27/11)
LINK_CURSO = "https://nova.academiaassai.com.br/cursos/"
LINK_CURSO_PAGINAS = {"academia-ideias-que-transformam.html"}

# não entram no formato das edições anteriores (busca do Webflow, páginas de erro, vazio)
APAGAR = ["busca.html", "401.html", "404.html", "gestao-versao-anterior.html"]
# o <main> das matérias termina num padding-bottom de 48px: o RODAPÉ sobe os 45px brancos de
# cima dele por cima desse padding (transparentes), e a barra preta fica a 48px do conteúdo,
# como no Webflow. (O padding era a "faixa azul-marinho" até a correção do fundo do .rv-main.)
SEM_FAIXA = {"index.html", "academia-ideias-que-transformam.html"}

# ---------------------------------------------------------------- fontes
# A exportação veio sem as fontes (src: url('../images/')). As enviadas pelo design ficam
# em 76/fonts/ (FS Lola Regular, Medium, Bold e ExtraBold). Não vieram itálicos: os da
# fonts/ da raiz têm as mesmas larguras de letra. A Raspoutine enviada tem os acentos
# quebrados no Chrome (README, armadilha 2): vale a cópia corrigida da raiz.
FONTES_RAIZ = ["FSLola-Italic.otf", "FSLola-MediumItalic.otf", "FSLola-BoldItalic.otf", "RaspoutineMedium-fix.otf"]
FONTES_ENVIADAS = ["FS-Lola.woff2", "FS-Lola.woff", "FS-Lola-Medium.woff2", "FS-Lola-Medium.woff",
                   "FS-Lola-Bold.woff2", "FS-Lola-Bold.woff", "FS-Lola-ExtraBold.woff2", "FS-Lola-ExtraBold.woff"]


def _web(nome):
    return f"url('../fonts/{nome}.woff2') format('woff2'), url('../fonts/{nome}.woff') format('woff')"


FONTES = {  # (família, peso, estilo) do @font-face exportado -> src
    ("FS Lola", "400", "normal"): _web("FS-Lola"),
    ("FS Lola", "500", "normal"): _web("FS-Lola-Medium"),
    ("FS Lola", "700", "normal"): _web("FS-Lola-Bold"),
    ("FS Lola", "800", "normal"): _web("FS-Lola-ExtraBold"),
    ("FS Lola", "400", "italic"): "url('../fonts/FSLola-Italic.otf') format('opentype')",
    ("FS Lola", "500", "italic"): "url('../fonts/FSLola-MediumItalic.otf') format('opentype')",
    ("FS Lola", "700", "italic"): "url('../fonts/FSLola-BoldItalic.otf') format('opentype')",
    ("Raspoutine", "500", "normal"): "url('../fonts/RaspoutineMedium-fix.otf') format('opentype')",
}


def liga_fontes(css):
    def troca(m):
        b = m.group(0)
        fam = re.search(r"font-family:\s*['\"]?([^;'\"]+)", b).group(1).strip()
        peso = (re.search(r"font-weight:\s*(\d+)", b) or [None, "400"])[1]       # padrões do CSS
        estilo = (re.search(r"font-style:\s*(\w+)", b) or [None, "normal"])[1]
        src = FONTES.get((fam, peso, estilo))
        return re.sub(r"src:\s*url\(['\"]?\.\./images/['\"]?\)[^;]*;", f"src: {src};", b) if src else b
    css = re.sub(r"@font-face\s*{[^}]*}", troca, css)
    assert "../images/')" not in css and '../images/")' not in css, "fonte sem arquivo no CSS exportado"
    return css


# ---------------------------------------------------------------- CDN -> local
# Os arquivos locais foram baixados do CDN do Webflow e otimizados (CRF 28, até 1280px,
# áudio só no outburgers) quando ficaram menores que o original. Arquivo novo no CDN:
# baixe para 76/videos/ ou 76/js/ e acrescente aqui.
CDN_HOST = "https://cdn.prod.website-files.com/6ae120959d4de28ff1b3d8e8"
MIDIA = {  # nome no CDN -> arquivo em 76/
    "6afcb0772c962fe7776dda34_principal76-abertura.mp4": "videos/principal76-abertura.mp4",
    "6afcb125b0edfb198dc0bb4a_principal76-cozinha.mp4": "videos/principal76-cozinha.mp4",
    "6afcb125c047387ccb40fff0_gestao76-abertura.mp4": "videos/gestao76-abertura.mp4",
    "6afcb125e2975eebc2dc34c8_delivery76-outburgers.mp4": "videos/delivery76-outburgers.mp4",
    "6b05a6ce3d5492fcf20187f8_noticias76-corrida-fortaleza.mp4": "videos/noticias76-corrida-fortaleza.mp4",
    "6b05a6ce1cb336d8cb4a9735_noticias76-corrida-fortaleza-poster.jpg": "videos/noticias76-corrida-fortaleza-poster.jpg",
}
# ACADEMIA: o script monta o endereço com CDN + nome; os dois passam a ser locais
ACADEMIA_CDN_BASE = "var CDN='https://cdn.prod.website-files.com/6ae120959d4de28ff1b3d8e8/';"
ACADEMIA_VIDEOS = ["m76-hero-ia", "m76-capa-curso", "m76-trecho-aula1", "m76-trecho-aula2", "m76-trecho-aula3"]
ACADEMIA_HASH = {"m76-hero-ia": "6ae2117f2ba31b0216a9acd3", "m76-capa-curso": "6ae175e4b01bcbfdb71be340",
                 "m76-trecho-aula1": "6ae175f2025b704c26c25ea1", "m76-trecho-aula2": "6ae175f27c5ba8140e3d8da6",
                 "m76-trecho-aula3": "6ae175f2885f726d0a4d697b"}
SCRIPTS_CDN = {  # trecho do endereço -> arquivo em 76/
    "rvlistasemmemoria-1.0.0.js": "js/rvlistasemmemoria-1.0.0.js",
    "corridas_video_botoes-1.0.0.js": "js/corridas_video_botoes-1.0.0.js",
}
JQUERY_CDN = "https://d3e54v103j8qbb.cloudfront.net/js/jquery-3.5.1.min.dc5e7f18c8.js?site=6ae120959d4de28ff1b3d8e8"


# ---------------------------------------------------------------- CSS
def bloco(css, ini):
    """fim (exclusivo) do bloco { } que abre em css[ini-1] == '{'"""
    d, j = 1, ini
    while d:
        c = css[j]
        if c == "{": d += 1
        elif c == "}": d -= 1
        elif c in "\"'":  # pula strings
            j = css.index(c, j + 1)
        j += 1
    return j


def forca_celular(css):
    """desembrulha @media (max-width) no lugar; descarta @media (min-width)."""
    out, i = [], 0
    pat = re.compile(r"@media([^{]*){")
    while True:
        m = pat.search(css, i)
        if not m:
            out.append(css[i:]); break
        out.append(css[i:m.start()])
        j = bloco(css, m.end())
        q = m.group(1)
        if "max-width" in q and "min-width" not in q:
            out.append(css[m.end():j - 1])
        elif "min-width" in q:
            pass
        else:
            out.append(css[m.start():j])
        i = j
    return "".join(out)


def vw_em_px(css):
    # no celular (tela < 402px) a coluna é a tela: vw continua valendo; na coluna de
    # 402px do desktop, trava no valor de uma janela de 402px. Não mexe em nomes ("--x-vw").
    return re.sub(r"(?<![\w-])(\d*\.?\d+)vw\b",
                  lambda m: f"min({m.group(1)}vw, {float(m.group(1)) * COL / 100:g}px)", css)


def sem_fundo_main(css):
    """Correção do cliente (26/11): o background-color da classe .rv-main (o <main id="materia">
    de todas as matérias) foi uma edição errada no Designer e saiu; a classe fica só com o
    padding-bottom. A nossa exportação trazia #1a1f3a (azul-marinho: texto preto sobre ele em
    várias seções); a do cliente, #d8f2f3. Numa exportação já corrigida isto não muda nada."""
    return re.sub(r"(?m)^([ \t]*\.rv-main\s*\{)([^}]*)\}",
                  lambda m: m.group(1) + re.sub(r"\n[ \t]*background-color:[^;]*;", "", m.group(2)) + "}",
                  css)


def gestao_como_antes(css):
    """GESTÃO como estava aprovada: o export v2 (27/11) passou as faixas .rv-g-ciano e .rv-g-onda para
    #d8f2f3 opaco; a pedido do cliente, ficam como no export anterior (ciano translúcido #00bebe33 na
    faixa e a onda sem fundo)."""
    css = re.sub(r"(?m)^(\.rv-g-onda\s*\{[^}]*?)\n[ \t]*background-color:\s*#d8f2f3;", r"\1", css)
    css = re.sub(r"(?m)^(\.rv-g-ciano\s*\{[^}]*?background-color:\s*)#d8f2f3;", r"\g<1>#00bebe33;", css)
    return css


def converte_css(css):
    return gestao_como_antes(sem_fundo_main(vw_em_px(forca_celular(css))))


def sizes_402(valor):
    """sizes de um <img> para a coluna: o desktop baixava fotos de 920px+ para mostrar em 402px.
    Avalia o original como numa janela de 402px; se der em vw, abaixo de 402px continua em vw."""
    for parte in (p.strip() for p in valor.split(",")):
        m = re.match(r"\((max|min)-width:\s*(\d+)px\)\s*(.+)$", parte)
        if m:
            tipo, n, larg = m.group(1), int(m.group(2)), m.group(3)
            if not ((tipo == "max" and COL <= n) or (tipo == "min" and COL >= n)):
                continue
            parte = larg
        v = re.fullmatch(r"(\d*\.?\d+)vw", parte)
        if v:
            return f"(max-width: {COL - 1}px) {parte}, {float(v.group(1)) * COL / 100:g}px"
        return parte
    return valor


def converte_sizes(html):
    return re.sub(r'(<img\b[^>]*\bsizes=")([^"]*)(")', lambda m: m.group(1) + sizes_402(m.group(2)) + m.group(3), html)


# ---------------------------------------------------------------- HTML fixos
def gtm(i):
    return ("<!-- Google Tag Manager -->\n<script>\n(function(w,d,s,l,i){\n  w[l]=w[l]||[];\n"
            "  w[l].push({'gtm.start': new Date().getTime(),event:'gtm.js'});\n"
            "  var f=d.getElementsByTagName(s)[0],j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';\n"
            "  j.async=true;\n  j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;\n"
            "  f.parentNode.insertBefore(j,f);\n"
            f"}})(window,document,'script','dataLayer','{i}');\n</script>\n<!-- End Google Tag Manager -->")


# rolagem inicial do menu do celular: os mesmos valores dos js da #75 (o menu é igual
# até ACADEMIA). NOTÍCIAS: a #75 pede 596 (item em x=159), mas abre em 0 por erro; sem
# COLUNA, o mesmo x dá 535.
ROLAGEM = {"CAPA": 0, "PRINCIPAL": 0, "GESTÃO": 0, "MKT DIGITAL": 7, "PRODUTO": 79, "CONSUMIDOR": 159,
           "DELIVERY": 240, "NOVO NEGÓCIO": 323, "ACADEMIA ASSAÍ": 357, "NOTÍCIAS DO ASSAÍ": 535}


def head_html(ativo, logo):
    itens = []
    for rot, alvo, cor, _local in shell_sync.MENU:
        if rot == ativo:
            itens.append(f'        <li style="--mc:{cor}" class="is-active"><a href="../{alvo}" aria-current="page" target="_blank" rel="noopener">{rot}</a></li>')
        else:
            itens.append(f'        <li style="--mc:{cor}"><a href="../{alvo}" target="_blank" rel="noopener">{rot}</a></li>')
    return "\n".join([
        "  <!-- ============ COMPONENTE HEAD (#75) ============ -->",
        '  <header class="head">',
        '    <div class="head-brand">',
        f'      <img class="head-logo" src="{logo}" alt="Assaí Bons Negócios" width="283" height="30">',
        "    </div>",
        f'    <nav class="head-nav" aria-label="Seções da revista" data-rolagem="{ROLAGEM[ativo]}">',
        "      <ul>", *itens, "      </ul>",
        "    </nav>",
        "  </header>",
    ])


FOOT = """  <!-- ============ COMPONENTE RODAPE (#75) ============ -->
  <footer class="foot">
    <span class="foot-bar" aria-hidden="true"></span>
    <a class="foot-top" href="#" aria-label="Voltar ao topo"><img src="../assets/imgGroup8650.svg" alt=""></a>
    <button class="foot-share" type="button" aria-label="Compartilhar">
      <img class="foot-share-a" src="../assets/imgGroup.svg" alt="">
      <img class="foot-share-b" src="../assets/imgVector1.svg" alt="">
      <img class="foot-share-c" src="../assets/imgVector2.svg" alt="">
    </button>
    <span class="foot-brand"><img src="../assets/imgGroup2.svg" alt="Assaí Atacadista"></span>
    <a class="foot-stores" href="https://www.assai.com.br/nossas-lojas" target="_blank" rel="noopener noreferrer">NOSSAS LOJAS <img src="../assets/imgGroup8651.svg" alt=""></a>
  </footer>"""


def secoes(s):
    """(início, fim, tag de abertura) de cada <section>, inclusive as aninhadas, na ordem da página."""
    pilha, out = [], []
    for m in re.finditer(r"<(/?)section\b[^>]*>", s):
        if m.group(1):
            ini = pilha.pop()
            out.append((ini.start(), m.end(), ini.group(0)))
        else:
            pilha.append(m)
    assert not pilha, "<section> sem fechamento"
    return sorted(out)


def insere_anuncio(s, onde, ancora, anuncio_html):
    """Insere o anúncio na página conforme `onde` (ver ANUNCIOS)."""
    if onde == "antes-da-tag":
        i = s.index(ancora)
        return s[:i] + anuncio_html + "\n          " + s[i:]
    if onde in ("depois", "antes"):
        alvos = [x for x in secoes(s) if ancora in x[2]]
    else:
        pos = s.index(ancora)
        alvos = sorted((x for x in secoes(s) if x[0] < pos < x[1]), key=lambda x: x[1] - x[0])
    assert alvos, f"âncora do anúncio não encontrada: {ancora}"
    ini, fim, _ = alvos[0]
    if onde.startswith("depois"):
        return s[:fim] + "\n      " + anuncio_html + s[fim:]
    return s[:ini] + anuncio_html + "\n      " + s[ini:]


def converte_html(nome, s):
    ativo, cor, logo, estilo_logo = PAGINAS[nome]
    for trecho in REMOVER_TRECHOS.get(nome, []):
        assert s.count(trecho) == 1, f"trecho a remover não encontrado (ou repetido) em {nome}: {trecho[:50]}"
        s = s.replace(trecho, "")
    for velho, novo, alt in TROCAR_IMAGENS.get(nome, []):
        s, n = re.subn(r'<img src="' + re.escape(velho) + r'"([^>]*?) alt="[^"]*"',
                       lambda m: f'<img src="{novo}"' + m.group(1) + f' alt="{escape(alt)}"', s)
        assert n == 1, f"imagem a trocar não encontrada em {nome}: {velho}"
    for titulo in ROTULOS_SECOES.get(nome, []):
        s, n = re.subn(r'(<section aria-label=")[^"]*(" class="rv-n2-sec">\s*<div class="rv-n2-col">\s*'
                       r'<h2 class="rv-n2-inter">(?:<strong>)?)' + re.escape(titulo),
                       lambda m: m.group(1) + escape(titulo) + m.group(2) + titulo, s)
        assert n == 1, f"seção não encontrada em {nome}: {titulo}"

    # --- <head> ---
    s = s.replace("<html ", '<html lang="pt-BR" ', 1) if " lang=" not in s[:300] else s
    s = s.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n' + gtm("GTM-MS6VK9B") + "\n" + gtm("GTM-W6GXJGP7"), 1)
    # CSS próprios com versão; o forçado para celular mora nos mesmos arquivos
    for c in ("normalize.css", "webflow.css", "assai-76.webflow.css"):
        s = s.replace(f'href="css/{c}"', f'href="css/{c}?v={V}"')
    s = converte_sizes(s)
    # favicon: o do Webflow (um "ô" magenta) sai; como nas edições anteriores (73-75), que não
    # declaram nenhum, fica o ícone padrão do Assaí do servidor (/favicon.ico)
    s = re.sub(r'[ \t]*<link\b[^>]*\brel="(?:icon|shortcut icon|apple-touch-icon)"[^>]*>\r?\n?', "", s)
    # estilos embutidos: mesmo tratamento do CSS
    s = re.sub(r"(<style[^>]*>)(.*?)(</style>)", lambda m: m.group(1) + converte_css(m.group(2)) + m.group(3), s, flags=re.S)
    # cor/logo do HEAD (#75) e invólucro, depois de todo o CSS da página
    extra_logo = f"\n.head-logo {{ {estilo_logo}; }}" if estilo_logo else ""
    extra_logo += f"\n/* ajuste da aprovação (scripts/webflow76.py, AJUSTES) */\n{AJUSTES[nome]}" if nome in AJUSTES else ""
    s = s.replace("</head>",
                  f'  <link href="css/revista76.css?v={V}" rel="stylesheet" type="text/css">\n'
                  f"  <style>.head {{ --head-bg: {cor}; }}{extra_logo}</style>\n"
                  '  <link href="../css/shell.css?v=74-117" rel="stylesheet" type="text/css">\n'
                  "</head>", 1)

    # --- <body> ---
    ib = s.index("<body"); ib = s.index(">", ib) + 1
    fim = s.index('<script src="' + JQUERY_CDN, ib)   # o corpo visível termina antes dos scripts finais
    corpo = s[ib:fim]
    cab = re.search(r'<header\b[^>]*class="rv-cab\b[^"]*"[^>]*>.*?</header>', corpo, re.S)
    rod = re.search(r'<footer class="rv-rod">.*?</footer>', corpo, re.S)
    assert cab and rod, nome
    antes, meio, depois = corpo[:cab.start()], corpo[cab.end():rod.start()], corpo[rod.end():]
    casca = shell_sync.casca("76", ativo)
    classe = "page" if nome in SEM_FAIXA else "page tem-faixa"
    novo = ("\n" + casca + "\n\n" + f'<div class="{classe}">\n\n' + head_html(ativo, logo) + "\n\n"
            + antes.strip() + meio.rstrip() + "\n" + depois.strip() + "\n\n" + FOOT + "\n\n</div>\n")
    s = s[:ib] + novo + s[fim:]
    for onde, ancora, anuncio_html in ANUNCIOS.get(nome, []):
        s = insere_anuncio(s, onde, ancora, anuncio_html)
    if nome in HERO_VIDEO:
        s, n = re.subn(r'data-src="[^"]*principal76-abertura\.mp4"', f'data-src="banners/{HERO_VIDEO[nome]}?v={V}" data-som', s)
        assert n == 1, "hero da capa: data-src do Webflow não encontrado"
    for classe_card, arq in CARDS_VIDEO.get(nome, {}).items():
        s, n = re.subn(r'(<a[^>]*class="rv-cp-card[^"]*' + re.escape(classe_card) + r'[^"]*")',
                       lambda m: m.group(1) + f' data-video="banners/{arq}?v={V}"', s, count=1)
        assert n == 1, f"card da capa não encontrado: {classe_card}"

    # --- scripts ---
    # cabeçalho/rodapé do Webflow saíram: o script deles também
    s = re.sub(r"(<!--\s*Revista: cabe[^>]*-->\s*)?<script>\s*\(function\(\)\{\s*var reduz=[^<]*?EDICOES.*?</script>", "", s, count=1, flags=re.S)
    # ScrollTrigger do CDN do Webflow: carregado sem o GSAP e sem uso nas páginas
    s = re.sub(r'\s*<script src="https://cdn\.prod\.website-files\.com/gsap/[^"]*ScrollTrigger[^"]*"[^>]*></script>', "", s)
    s = s.replace(JQUERY_CDN, f"js/jquery-3.5.1.min.js?v={V}")
    s = re.sub(r'(\s*integrity="[^"]*"\s*crossorigin="anonymous")', "", s) if f"js/jquery-3.5.1.min.js" in s else s
    s = s.replace('src="js/webflow.js"', f'src="js/webflow.js?v={V}"')
    for trecho, dest in SCRIPTS_CDN.items():
        s = re.sub(r'src="https://cdn\.prod\.website-files\.com/[^"]*' + re.escape(trecho) + '"', f'src="{dest}?v={V}"', s)
    for cdn_nome, dest in MIDIA.items():
        s = s.replace(f"{CDN_HOST}/{cdn_nome}", dest)
    if ACADEMIA_CDN_BASE in s:
        s = s.replace(ACADEMIA_CDN_BASE, "var CDN='videos/';")
        for n in ACADEMIA_VIDEOS:
            s = s.replace(f"'{ACADEMIA_HASH[n]}_{n}.mp4'", f"'{n}.mp4'")
    # ACADEMIA: os dois botões "Acesse o curso" (a exportação traz href="#" e LINK_CURSO='#')
    if nome in LINK_CURSO_PAGINAS:
        s = s.replace("var LINK_CURSO='#';", f"var LINK_CURSO='{LINK_CURSO}';")
        s, n = re.subn(r'<a href="#"( class="rv-botao )', rf'<a href="{LINK_CURSO}" target="_blank" rel="noopener"\1', s)
        assert n == 2, f"botões 'Acesse o curso' esperados: 2, achados: {n}"
    # comportamentos que dependiam da largura da janela/do cabeçalho do Webflow
    s = s.replace("window.matchMedia('(max-width: 991px)')", "window.matchMedia('all')")   # CONSUMIDOR: carrossel de celular sempre ligado
    s = s.replace("document.querySelector('.rv-cab, .rv-header, header')", "document.querySelector('.rv-cab')")  # GESTÃO: não confundir com o HEAD da #75
    # invólucro: HEAD e RODAPÉ reduzidos abaixo de 402px, voltar ao topo (sem o js/shell.js da
    # #75: o transform: scale dele quebrava os position: sticky das matérias)
    i = s.rfind("</body>")
    s = s[:i] + f'  <script src="js/revista76.js?v={V}"></script>\n' + s[i:]
    if "data-ad-carousel" in s:   # carrossel de publicidade: o script padrão da revista (o da #75)
        s = s.replace(f'  <script src="js/revista76.js?v={V}"></script>',
                      f'  <script src="../73/js/ad-carousel.js?v=73-34"></script>\n'
                      f'  <script src="js/revista76.js?v={V}"></script>', 1)
    return s


REVISTA76_CSS = """/* =========================================================
   Revista Assaí Bons Negócios #76 — invólucro das páginas vindas do Webflow
   Coluna de 402px, HEAD e RODAPÉ da #75 (mesmas medidas de css/base.css).
   A cor da faixa do HEAD vem de --head-bg, definida em cada página.

   Abaixo de 402px o conteúdo do Webflow é fluido (ocupa a tela) e só o HEAD e o
   RODAPÉ, desenhos fixos de 402px, são reduzidos (zoom, em js/revista76.js).
   Não usa o transform: scale do js/shell.js da #75: com ele os position: sticky
   das matérias (painéis que acompanham a rolagem) saíam da tela.
   ========================================================= */

.page {
  width: 100%;
  max-width: 402px;
  margin: 0 auto;
  background: #fff;
  /* clip, e nao hidden: hidden faria do .page o recipiente dos position: sticky
     das materias (paineis que acompanham a rolagem) e eles parariam de grudar */
  overflow-x: clip;
}

/* ---------- reset so dos componentes da #75 (o conteudo do Webflow tem o seu) ----------
   :where() tem peso zero: as regras dos componentes abaixo (ex.: o branco do
   "NOSSAS LOJAS") vencem o reset (README, armadilha 15) */
:where(.head, .foot), :where(.head, .foot) * { box-sizing: border-box; }
:where(.head, .foot) img { display: block; max-width: none; }
:where(.head) ul { margin: 0; padding: 0; list-style: none; }
:where(.head, .foot) a { color: inherit; text-decoration: none; }
:where(.foot) button { font: inherit; color: inherit; background: none; border: 0; padding: 0; cursor: pointer; }

/* =========================================================
   COMPONENTE HEAD  (402 x 182)
   ========================================================= */
.head { position: relative; width: 402px; height: 182px; overflow: hidden; background: #fff; }
.head-brand { height: 141px; background: var(--head-bg, #004696); position: relative; }
.head-logo { position: absolute; width: 283px; height: 30px; top: 78px; left: 50%; margin-left: -147px; }

.head-nav {
  height: 41px;
  background: #d9d9d9;
  overflow-x: auto;
  overflow-y: hidden;
  scrollbar-width: none;
}
.head-nav::-webkit-scrollbar { display: none; }
.head-nav ul { display: flex; align-items: flex-start; gap: 14px; padding: 5px 0 0 8px; height: 41px; width: max-content; }
.head-nav li { border-bottom: 5px solid var(--mc); display: flex; align-items: center; justify-content: center; }
.head-nav a {
  font-family: "Inter", "FS Lola", Arial, sans-serif;
  font-size: 11px; font-weight: 400; color: #000; white-space: nowrap;
  padding: 10px 0 4px; line-height: normal;
}
.head-nav .is-active a { font-weight: 700; }

/* =========================================================
   COMPONENTE RODAPE  (402 x 116)
   ========================================================= */
.foot { position: relative; width: 402px; height: 116px; background: #fff; overflow: hidden; font-family: "FS Lola", "Segoe UI", Arial, sans-serif; -webkit-font-smoothing: antialiased; }
.foot-bar { position: absolute; left: 0; top: 45px; width: 402px; height: 71px; background: #000; display: block; }

.foot-top { position: absolute; left: 18px; top: 72px; width: 19px; height: 18px; display: flex; align-items: center; justify-content: center; }
.foot-top img { width: 18px; height: 19px; transform: rotate(90deg); }

.foot-share { position: absolute; left: 50px; top: 72px; width: 17px; height: 20px; display: block; }
.foot-share-a { position: absolute; left: 0; top: 0; width: 17px; height: 20px; }
.foot-share-b { position: absolute; left: 5px; top: 4px; width: 6px; height: 4px; }
.foot-share-c { position: absolute; left: 5px; top: 12px; width: 6px; height: 4px; }

.foot-brand { position: absolute; left: 169px; top: 62px; width: 50px; height: 37px; overflow: hidden; display: block; }
.foot-brand img { width: 50px; height: 37px; }

.foot-stores {
  position: absolute; left: 292px; top: 76.9px;
  font-size: 10px; font-weight: 500; color: #fff; white-space: nowrap; line-height: normal;
}
.foot-stores img { position: absolute; left: 70.5px; top: -4.9px; width: 20px; height: 19px; }

/* materias cujo <main> termina no padding-bottom de 48px do Webflow: o RODAPE sobe os
   45px brancos de cima por cima do padding (transparentes), e a barra preta fica a 48px
   do conteudo, como no Webflow (sem somar os dois espacos) */
.page.tem-faixa > .foot { margin-top: -45px; background: transparent; }

/* publicidade (ANUNCIOS no scripts/webflow76.py): imagem na largura da coluna, ou story de video
   9:16; branco acima, como a Predilecta na #75, e a etiqueta "Publicidade" discreta no canto */
.rv76-pub { margin: 0; padding-top: 22px; background: #fff; }
.rv76-pub-rot { display: block; width: max-content; margin: 0; padding: 1px 6px;
  border: 1px solid #c8c8c8; border-radius: 3px; font: 500 10px/14px "FS Lola", Arial, sans-serif;
  letter-spacing: .08em; text-transform: uppercase; color: #6b6b6b; }
/* capa: botao de som do hero (igual ao da #75: bolinha 45px com o icone do alto-falante) */
.rv76-hero { position: relative; }
.rv76-som { position: absolute; right: 16px; top: 16px; z-index: 4; width: 45px; height: 45px; padding: 0; border: 0; background: none; cursor: pointer; }
.rv76-som-bg { position: absolute; left: 0; top: 0; width: 45px; height: 45px; }
.rv76-som-ico { position: absolute; left: 4px; top: 4px; width: 37px; height: 37px; object-fit: cover; }
.rv76-som:focus-visible { outline: 3px solid #FFAA00; outline-offset: 2px; border-radius: 50%; }
/* capa: video do card de corridas, enquadrado no rosto (como a imagem: object-position no alto) */
.rv-cp-card.is-cp-n2 .rv-cp-video { object-position: 50% 18%; }
.rv76-pub img, .rv76-pub video { display: block; width: 100%; height: auto; }
.rv76-pub video { aspect-ratio: 9 / 16; object-fit: cover; background: #fff; }
/* carrossel de publicidade (o padrao da #75, 73/js/ad-carousel.js): 1 slide por vez, bolinhas embaixo */
.rv76-car-trilho { display: flex; width: 100%; overflow-x: auto; overflow-y: hidden;
  scroll-snap-type: x mandatory; scrollbar-width: none; -webkit-overflow-scrolling: touch;
  touch-action: pan-x pan-y; overscroll-behavior-x: contain; cursor: grab; }
/* durante o arraste com mouse (a classe vem do ad-carousel.js) o snap sai: com ele ligado o
   navegador devolve o scroll a cada movimento e o mouse nao arrasta. Ao soltar, o snap volta
   e escolhe o slide mais proximo */
.rv76-car-trilho.is-dragging { cursor: grabbing; scroll-snap-type: none; }
.rv76-car-trilho::-webkit-scrollbar { display: none; }
.rv76-car-slide { flex: 0 0 100%; aspect-ratio: var(--rv76-car-ratio, 375 / 391); scroll-snap-align: start;
  scroll-snap-stop: always; overflow: hidden; }
.rv76-car-slide img { display: block; width: 100%; height: 100%; object-fit: cover; pointer-events: none; }
.rv76-car-pontos { height: 32px; display: flex; align-items: center; justify-content: center; gap: 8px; background: #fff; }
.rv76-car-pontos button { width: 8px; height: 8px; padding: 0; border: 0; border-radius: 50%;
  background: rgba(0, 0, 0, .28); cursor: pointer; }
.rv76-car-pontos button.is-active { background: #004696; }
/* capa: ocupa a linha inteira da grade de cards (que tem 8px de espaco entre as linhas) */
.rv76-pub--grade { grid-column: 1 / -1; padding-top: 0; }
/* dentro da coluna de texto (DELIVERY): sai dos 22px de margem e ocupa a largura da pagina */
.rv76-pub--dentro { margin: 24px calc(50% - min(50vw, 201px)); padding-top: 0; }

/* carrosseis de rolagem lateral do Webflow: com mouse, arrastar (js/revista76.js) */
@media (hover: hover) and (pointer: fine) {
  .page .rv-arrastavel { cursor: grab; user-select: none; }
  .page .rv-arrastavel.is-arrastando { cursor: grabbing; }
}
"""

REVISTA76_JS = """/* Revista Assaí #76 — invólucro das páginas vindas do Webflow (comportamento igual ao da #75) */
(function () {
  "use strict";
  /* endereço deste arquivo (76/js/revista76.js): os caminhos montados aqui valem tanto nas páginas
     da 76/ quanto na capa da raiz, que carrega o mesmo arquivo */
  var BASE_JS = document.currentScript ? document.currentScript.src : location.href;

  /* HEAD e RODAPÉ sao desenhos de 402px: em telas menores, reduzidos na proporcao.
     zoom (e nao transform) para que a caixa ocupe no fluxo a altura reduzida. */
  var FRAME_W = 402;
  var fixos = document.querySelectorAll(".page > .head, .page > .foot");
  function ajusta() {
    var w = document.documentElement.clientWidth || window.innerWidth;
    var z = w < FRAME_W ? String(w / FRAME_W) : "";
    for (var i = 0; i < fixos.length; i++) fixos[i].style.zoom = z;
  }
  ajusta();
  window.addEventListener("resize", ajusta);
  window.addEventListener("orientationchange", ajusta);

  /* menu do celular: a faixa abre rolada até o item ativo (posição de cada página no data-rolagem) */
  var nav = document.querySelector(".head-nav");
  if (nav) nav.scrollLeft = parseInt(nav.getAttribute("data-rolagem"), 10) || 0;

  /* voltar ao topo */
  var toTop = document.querySelector(".foot-top");
  if (toTop) {
    toTop.addEventListener("click", function (e) {
      e.preventDefault();
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  }

  /* carrosseis de rolagem lateral do Webflow: ideias do DELIVERY ([data-carrossel]) e
     beneficios do Assai Pay na NOTICIAS ([data-faixa], que ja tem setas e pontos).
     No celular sao rolagem nativa (dedo), que o mouse nao arrasta. Com mouse: arrastar
     anda um item por vez e para nas pontas, como os carrosseis da #74/#75. O dedo
     continua com a rolagem nativa; indicadores, setas e pontos acompanham a rolagem. */
  var faixas = [];
  var q1 = document.querySelectorAll(".page [data-carrossel]");
  for (var k = 0; k < q1.length; k++) faixas.push([q1[k], q1[k].children]);
  var q2 = document.querySelectorAll(".page [data-faixa]");
  for (k = 0; k < q2.length; k++) {
    var jan = q2[k].querySelector(".rv-nt-janela");
    if (jan) faixas.push([jan, q2[k].querySelectorAll(".rv-nt-painel")]);
  }
  for (k = 0; k < faixas.length; k++) (function (lista, itens) {
    var x0 = null, s0 = 0, moveu = false, id = 0;
    function posicoes() {
      var p = [];
      for (var i = 0; i < itens.length; i++) p.push(itens[i].offsetLeft - itens[0].offsetLeft);
      return p;
    }
    lista.classList.add("rv-arrastavel");
    lista.addEventListener("pointerdown", function (e) {
      if (e.pointerType !== "mouse" || e.button !== 0) return;
      x0 = e.clientX; s0 = lista.scrollLeft; moveu = false; id = e.pointerId;
      lista.style.scrollSnapType = "none";
      lista.classList.add("is-arrastando");
      try { lista.setPointerCapture(id); } catch (err) {}
    });
    lista.addEventListener("pointermove", function (e) {
      if (x0 === null) return;
      var dx = e.clientX - x0;
      if (Math.abs(dx) > 3) moveu = true;
      lista.scrollLeft = s0 - dx;
    });
    function solta(e) {
      if (x0 === null) return;
      var dx = e.clientX - x0, p = posicoes(), i = 0, melhor = Infinity;
      x0 = null;
      for (var j = 0; j < p.length; j++) {           // item em que o arraste começou
        if (Math.abs(p[j] - s0) < melhor) { melhor = Math.abs(p[j] - s0); i = j; }
      }
      if (Math.abs(dx) > 40) i += dx < 0 ? 1 : -1;
      i = Math.max(0, Math.min(p.length - 1, i));
      lista.classList.remove("is-arrastando");
      try { lista.releasePointerCapture(id); } catch (err) {}
      lista.scrollTo({ left: p[i], behavior: "smooth" });
      setTimeout(function () { lista.style.scrollSnapType = ""; }, 450);
    }
    lista.addEventListener("pointerup", solta);
    lista.addEventListener("pointercancel", solta);
    lista.addEventListener("dragstart", function (e) { e.preventDefault(); });
    lista.addEventListener("click", function (e) {
      if (moveu) { e.preventDefault(); e.stopPropagation(); moveu = false; }
    }, true);
  })(faixas[k][0], faixas[k][1]);

  /* carrossel de publicidade (73/js/ad-carousel.js): com mouse, arrastar mais de 40px anda um slide
     (so o snap do navegador exigiria passar da metade da largura); com o dedo segue a rolagem nativa */
  Array.prototype.forEach.call(document.querySelectorAll(".page .rv76-car-trilho"), function (t) {
    var x0 = null, i0 = 0;
    t.addEventListener("pointerdown", function (e) {
      if (e.pointerType !== "mouse" || e.button !== 0) return;
      x0 = e.clientX; i0 = Math.round(t.scrollLeft / (t.clientWidth || 1));
    });
    t.addEventListener("pointerup", function (e) {
      if (x0 === null) return;
      var dx = e.clientX - x0; x0 = null;
      if (Math.abs(dx) < 40) return;
      var i = Math.max(0, Math.min(t.children.length - 1, i0 + (dx < 0 ? 1 : -1)));
      t.scrollTo({ left: i * t.clientWidth, behavior: "smooth" });
    });
    t.addEventListener("pointercancel", function () { x0 = null; });
  });

  /* publicidade (ANUNCIOS no webflow76.py): conjuntos de banners/stories mostram um sorteado por visita
     (img ou video); story em video e mudo, em loop, e so toca enquanto aparece (com "reduzir movimento":
     parado, com controles) */
  var pubs = document.querySelectorAll(".page [data-rv76-random]");
  for (var pi = 0; pi < pubs.length; pi++) {
    try {
      var sorteio = JSON.parse(pubs[pi].getAttribute("data-rv76-random"));
      var it = sorteio[Math.floor(Math.random() * sorteio.length)];
      var im = pubs[pi].querySelector("img"), vd = pubs[pi].querySelector("video");
      if (im && it) { im.src = it[0]; im.alt = it[1]; if (it[2]) im.width = it[2]; if (it[3]) im.height = it[3]; }
      if (vd && it) { vd.src = it[0]; vd.setAttribute("aria-label", it[1]); vd.load(); }
    } catch (err) {}
  }
  var reduzPub = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  Array.prototype.forEach.call(document.querySelectorAll(".page .rv76-pub video"), function (v) {
    v.muted = true;
    if (reduzPub || !("IntersectionObserver" in window)) { v.controls = true; return; }
    new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (e.isIntersecting) { var pr = v.play(); if (pr && pr.catch) pr.catch(function () {}); } else { v.pause(); }
      });
    }, { threshold: 0.4 }).observe(v);
  });

  /* capa: o hero (video criado pelo script do Webflow a partir do data-src) comeca mudo; o botao de som
     (o da #75) liga e desliga o audio sem abrir a materia. O video pausa fora da tela, para o som nao seguir
     quem rolou para os cards. O botao fica ao lado do link (nao dentro dele), num invólucro do hero. */
  var heroSom = document.querySelector(".rv-cp-hero[data-som]");
  if (heroSom) {
    var hv = heroSom.querySelector("video");
    if (hv) {
      var wrap = document.createElement("div");
      wrap.className = "rv76-hero";
      heroSom.parentNode.insertBefore(wrap, heroSom);
      wrap.appendChild(heroSom);
      var bt = document.createElement("button");
      bt.type = "button"; bt.className = "rv76-som";
      bt.setAttribute("aria-label", "Ativar o som do vídeo"); bt.setAttribute("aria-pressed", "false");
      var som75 = function (a) { return new URL("../../75/assets/mkt/" + a + "?v=75-2", BASE_JS).href; };
      bt.innerHTML = '<img class="rv76-som-bg" src="' + som75("ellipse6.svg") + '" alt=""><img class="rv76-som-ico" src="' + som75("sound.png") + '" alt="">';
      wrap.appendChild(bt);
      hv.muted = true;
      bt.addEventListener("click", function (e) {
        e.preventDefault(); e.stopPropagation();
        var on = bt.getAttribute("aria-pressed") !== "true";
        hv.muted = !on;
        if (on && hv.paused) { var pp = hv.play(); if (pp && pp.catch) pp.catch(function () {}); }
        bt.setAttribute("aria-pressed", String(on));
        bt.setAttribute("aria-label", on ? "Desativar o som do vídeo" : "Ativar o som do vídeo");
      });
      if ("IntersectionObserver" in window && !reduzPub) {
        new IntersectionObserver(function (es) {
          es.forEach(function (e) {
            if (e.isIntersecting) { var pr = hv.play(); if (pr && pr.catch) pr.catch(function () {}); } else { hv.pause(); }
          });
        }, { threshold: 0.25 }).observe(heroSom);
      }
    }
  }

  /* capa: cards com data-video (CARDS_VIDEO no webflow76.py) trocam a imagem por video mudo em loop, que
     so toca enquanto o card aparece; com "reduzir movimento" fica so a imagem */
  Array.prototype.forEach.call(document.querySelectorAll(".rv-cp-card[data-video]"), function (c) {
    if (reduzPub) return;
    var cv = document.createElement("video");
    cv.className = "rv-cp-video";
    cv.src = c.getAttribute("data-video");
    cv.muted = true; cv.loop = true; cv.playsInline = true; cv.preload = "metadata";
    cv.setAttribute("muted", ""); cv.setAttribute("playsinline", ""); cv.setAttribute("aria-hidden", "true");
    c.insertBefore(cv, c.querySelector(".rv-cp-pelicula"));
    if (!("IntersectionObserver" in window)) { var p0 = cv.play(); if (p0 && p0.catch) p0.catch(function () {}); return; }
    new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (e.isIntersecting) { var pr = cv.play(); if (pr && pr.catch) pr.catch(function () {}); } else { cv.pause(); }
      });
    }, { threshold: 0.25 }).observe(c);
  });

  /* compartilhar: como no rodape do Webflow (compartilhamento do aparelho; sem ele,
     copia o link e o botao fica meio apagado por 1,2s) */
  var share = document.querySelector(".foot-share");
  if (share) {
    share.addEventListener("click", function (e) {
      e.preventDefault();
      var d = { title: document.title, url: location.href };
      if (navigator.share) {
        navigator.share(d).catch(function () {});
      } else if (navigator.clipboard) {
        navigator.clipboard.writeText(d.url).then(function () {
          share.setAttribute("aria-label", "Link copiado");
          share.style.opacity = ".5";
          setTimeout(function () { share.style.opacity = ""; share.setAttribute("aria-label", "Compartilhar"); }, 1200);
        });
      }
    });
  }
})();
"""


# A capa da raiz (index.html) é a da #76 (publicada em 30/11): a mesma 76/index.html, com os caminhos
# reescritos para a raiz (os da 76/ ganham "76/", os "../" perdem o prefixo) e a casca da raiz.
# Quando a #77 for publicada, desligue (False) e trate a raiz pela edição nova.
PUBLICA_CAPA_RAIZ = True


def caminho_raiz(u):
    if not u or re.match(r"(?i)^(?:[a-z][a-z0-9+.-]*:|//|#)", u):
        return u
    return u[3:] if u.startswith("../") else "76/" + u


def publica_capa_raiz(ver):
    s = (DEST / "index.html").read_text(encoding="utf-8")
    # caminhos dentro de JSON (sorteio) ou montados por script não seriam reescritos
    assert "data-rv76-random" not in s and "data-ad-carousel" not in s, "capa com sorteio/carrossel: rever publica_capa_raiz"

    def attr(m):
        nome, val = m.group(1), m.group(2)
        if nome == "srcset":
            val = ", ".join(" ".join([caminho_raiz(x.split()[0])] + x.split()[1:]) for x in val.split(","))
        else:
            val = caminho_raiz(val)
        return f' {nome}="{val}"'

    s = re.sub(r'\s(src|href|srcset|poster|data-src|data-video)="([^"]*)"', attr, s)
    (RAIZ / "index.html").write_text(s, encoding="utf-8", newline="")
    shell_sync.sincroniza("index.html", ver, False)   # casca da raiz (edição e caminhos)
    print("publicada: index.html (raiz)")


def main():
    # arquivos que a exportação não traz: baixados do CDN do Webflow (ver MIDIA/SCRIPTS_CDN)
    faltam = [d for d in [*MIDIA.values(), *SCRIPTS_CDN.values(), "js/jquery-3.5.1.min.js",
                          *(f"videos/{n}.mp4" for n in ACADEMIA_VIDEOS)] if not (DEST / d).exists()]
    if faltam:
        sys.exit("faltam em 76/ (baixar do CDN do Webflow): " + ", ".join(faltam))
    faltam = [f"{pg}: {novo}" for pg, lst in TROCAR_IMAGENS.items() for _, novo, _ in lst if not (DEST / novo).exists()]
    if faltam:
        sys.exit("faltam em 76/ (imagens de TROCAR_IMAGENS): " + ", ".join(faltam))
    faltam = [f for f in FONTES_ENVIADAS if not (DEST / "fonts" / f).exists()]
    if faltam:
        sys.exit("faltam fontes em 76/fonts/: " + ", ".join(faltam))
    novos = sorted(p.name for p in RAW.glob("*.html") if p.name not in PAGINAS and p.name not in APAGAR)
    if novos:
        sys.exit("página nova na exportação, acrescente em PAGINAS ou APAGAR: " + ", ".join(novos))

    # a exportação intacta por cima da 76/ (videos/ e os js baixados ficam)
    for p in RAW.iterdir():
        if p.name in APAGAR: continue
        if p.is_dir(): shutil.copytree(p, DEST / p.name, dirs_exist_ok=True)
        else: shutil.copy2(p, DEST / p.name)
    for nome in APAGAR:
        (DEST / nome).unlink(missing_ok=True)

    for nome in FONTES_RAIZ:
        shutil.copy2(RAIZ / "fonts" / nome, DEST / "fonts" / nome)
    for c in ("webflow.css", "assai-76.webflow.css"):
        f = DEST / "css" / c
        f.write_text(liga_fontes(converte_css(f.read_text(encoding="utf-8"))), encoding="utf-8")
    (DEST / "css/revista76.css").write_text(REVISTA76_CSS, encoding="utf-8")
    (DEST / "js/revista76.js").write_text(REVISTA76_JS, encoding="utf-8")

    (DEST / "images/head").mkdir(exist_ok=True)
    for nome, orig in LOGOS_75.items():
        shutil.copy2(RAIZ / orig, DEST / "images/head" / nome)

    ver = shell_sync.versao((RAIZ / "index.html").read_text(encoding="utf-8"))
    for nome in PAGINAS:
        f = DEST / nome
        s = f.read_text(encoding="utf-8")
        f.write_text(converte_html(nome, s), encoding="utf-8", newline="")
        shell_sync.sincroniza(f"76/{nome}", ver, False)   # css/js da casca do desktop
        print("convertida:", nome)
    if PUBLICA_CAPA_RAIZ:
        publica_capa_raiz(ver)


if __name__ == "__main__":
    main()

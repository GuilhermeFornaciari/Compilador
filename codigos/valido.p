fn soma(a: int, b: int) -> int {
    let r: int;
    r = a + b;
    return r;
}

fn media(x: float, y: float) -> float {
    return (x + y) / 2.0;
}

fn mostra(c: char) {
    println("char: {}", c);
}

fn main() {
    let i, total: int;
    let f: float;
    let c: char;
    i = 0;
    total = 0;
    f = 1.5;
    c = 'a';

    while i < 5 {
        total = soma(total, i);
        i = i + 1;
    }

    if total >= 10 {
        println("grande {}", total);
    } else if total == 5 {
        println("cinco {}", total);
    } else {
        println("pequeno {}", total);
    }

    {
        let z: int;
        z = 1;
        println("bloco {}", z);
    }

    f = media(f, 2.5);
    mostra(c);
    println("%f", f);
}

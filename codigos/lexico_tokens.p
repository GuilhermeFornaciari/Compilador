fn aux(a: int, b: int) -> int {
    return a - b;
}

fn main() {
    let i, j: int;
    let f, g: float;
    let c: char;
    i = 10;
    j = 3;
    f = 1.5;
    g = f / 0.5;
    c = '_';
    i = i * j;
    if i == j {
        j = 0;
    } else if i != j {
        i = aux(i, j);
    } else {
        j = 1;
    }
    if i <= j {
        j = 1;
    }
    if i >= j {
        j = 2;
    }
    if i > j {
        j = 3;
    }
    while j < 5 {
        j = j + 1;
    }
    println("i={} f={} c={}", i, f, c);
}

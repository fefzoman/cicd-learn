#include <stdio.h>

int main(void) {
    unsigned seen = 0, length = 0;
    int ch, digit = 0;
    for (;;) {
        ch = getchar();
        if (ch == EOF && ferror(stdin)) return 2;
        if (ch == '\n' || ch == EOF) {
            if (ch == EOF && length == 0) break;
            if (length != 3 || digit < '1' || digit > '3') return 1;
            unsigned bit = 1u << (digit - '1');
            if (seen & bit) return 1;
            seen |= bit;
            length = 0;
            if (ch == EOF) break;
        } else {
            if ((length == 0 && ch != '1') || (length == 1 && ch != '0') || length >= 3)
                return 1;
            if (length++ == 2) digit = ch;
        }
    }
    if (seen != 7) return 1;
    return puts("VALID BODY") == EOF || fflush(stdout) == EOF ? 2 : 0;
}

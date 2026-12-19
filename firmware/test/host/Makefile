CC ?= cc
CFLAGS ?= -std=c11 -Wall -Wextra -Werror -O1 -g -fsanitize=address,undefined
RULES = ../../components/rules
FEL = ../../components/felicity
VBAT = ../../components/vbat
SECT = ../../components/secteur
INC = -I$(RULES)/include -I$(FEL)/include -I$(VBAT)/include -I$(SECT)/include

all: test_rules test_felicity test_vbat test_secteur

test_rules: test_rules.c $(RULES)/rules.c $(RULES)/include/rules.h
	$(CC) $(CFLAGS) $(INC) -o $@ test_rules.c $(RULES)/rules.c

test_felicity: test_felicity.c $(FEL)/felicity_proto.c $(FEL)/include/felicity.h
	$(CC) $(CFLAGS) $(INC) -o $@ test_felicity.c $(FEL)/felicity_proto.c

test_vbat: test_vbat.c $(VBAT)/vbat_calc.c $(VBAT)/include/vbat_calc.h
	$(CC) $(CFLAGS) $(INC) -o $@ test_vbat.c $(VBAT)/vbat_calc.c

test_secteur: test_secteur.c $(SECT)/secteur_calc.c $(SECT)/include/secteur_calc.h
	$(CC) $(CFLAGS) $(INC) -o $@ test_secteur.c $(SECT)/secteur_calc.c

.PHONY: all test clean
test: all
	./test_rules
	./test_felicity
	./test_vbat
	./test_secteur

clean:
	rm -f test_rules test_felicity test_vbat test_secteur

CC ?= cc
CFLAGS ?= -std=c11 -Wall -Wextra -Werror -O1 -g -fsanitize=address,undefined
RULES = ../../components/rules
FEL = ../../components/felicity
INC = -I$(RULES)/include -I$(FEL)/include

all: test_rules test_felicity

test_rules: test_rules.c $(RULES)/rules.c $(RULES)/include/rules.h
	$(CC) $(CFLAGS) $(INC) -o $@ test_rules.c $(RULES)/rules.c

test_felicity: test_felicity.c $(FEL)/felicity_proto.c $(FEL)/include/felicity.h
	$(CC) $(CFLAGS) $(INC) -o $@ test_felicity.c $(FEL)/felicity_proto.c

.PHONY: all test clean
test: all
	./test_rules
	./test_felicity

clean:
	rm -f test_rules test_felicity

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from dependencies import pegar_sessao, verificar_token
from schemas import PedidoSchema, ItemPedidoSchema, ResponsePedidoSchema
from models import Pedido, Usuario, ItemPedido
from typing import List

order_router = APIRouter(prefix="/pedidos", tags=["Pedidos"], dependencies=[Depends(verificar_token)])

@order_router.get('/')
async def pedidos():
  """
  Essa é a rota padrão de pedidos. Todas as rotas do sistema de pedidos precisam de autenticação.
  """
  return {'mensagem': 'voce acessou a rota pedidos'}

@order_router.post("/pedido")
async def criar_pedido(pedido_schema: PedidoSchema, session: Session = Depends(pegar_sessao)):
  """
  Essa é a rota padrão de criação de pedidos. Cria um pedido "vazio" vinculado ao id de um usuario dono daquele pedido. 
  """
  novo_pedido = Pedido(usuario= pedido_schema.usuario)
  session.add(novo_pedido)
  session.commit()
  return {"mensagem": f"Pedido criado com sucesso. ID do pedido: {novo_pedido.id}"}

@order_router.post("/pedido/cancelar/{id_pedido}")
async def cancelar_pedido(id_pedido: int, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
  """
  Essa é a rota padrão de cancelamento de pedidos.
  Um pedido só pode ser cancelado caso pertença ao usuario a que está vinculado, ou caso o usuario tenha status "admin".
  """
  pedido = session.query(Pedido).filter(Pedido.id == id_pedido).first()

  if not pedido:
    raise HTTPException(status_code=400, detail="Pedido não encontrado.")
  
  if not usuario.admin and usuario.id != pedido.usuario:
    raise HTTPException(status_code=401, detail="Você não tem permissão de realizar esta modificação.")
  
  if pedido.status == "CANCELADO":
    raise HTTPException(status_code=401, detail="O pedido solicitado já está cancelado.")
  
  if pedido.status == "FINALIZADO":
    raise HTTPException(status_code=401, detail="Um pedido já finalizando não pode ser cancelado.")
  
  pedido.status = "CANCELADO"
  session.commit()

  return {
    "Mensagem": f"Pedido número: {pedido.id} cancelado com sucesso.",
    "pedido": pedido
  }

@order_router.get("/listar")
async def listar_pedidos(session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
  """
  Esta é a rota de listagem de todos os pedidos cadastrados no sistema.
  """
  if not usuario.admin:
    raise HTTPException(status_code=401, detail="Você não tem autorização para realizar esta ação.")
  else:
    pedidos = session.query(Pedido).all()
    return {
      "pedidos": pedidos
    }
  
@order_router.post("/pedido/adicionar-item/{id_pedido}")
async def adicionar_item_pedido(id_pedido: int,
                                item_pedido_schema: ItemPedidoSchema, 
                                session: Session = Depends(pegar_sessao), 
                                usuario: Usuario = Depends(verificar_token)):
  """
  Esta é a rota padrão para adicionar itens a um pedido.
  Um usuario só é permitido adicionar um item a um pedido caso esteja vinculado aquele pedido ou tenha status "admin".
  Primeiro deve-se informar o id do pedido em que serão adicionados os itens, e então sua quantidade, sabor, tamanho e valor unitário.
  """
  pedido = session.query(Pedido).filter(Pedido.id == id_pedido).first()

  if not pedido:
    raise HTTPException(status_code=400, detail="Pedido não encontrado")
  
  if not usuario.admin and usuario.id != pedido.usuario:
    raise HTTPException(status_code=401, detail="Você não tem permissão de realizar esta modificação.")
  
  item_pedido = ItemPedido(item_pedido_schema.quantidade, 
                           item_pedido_schema.sabor, 
                           item_pedido_schema.tamanho, 
                           item_pedido_schema.preco_unitario, 
                           id_pedido)
  session.add(item_pedido)
  pedido.calcular_preco()
  session.commit()
  return{
    "mensagem": "item criado com sucesso",
    "item_id": item_pedido.id,
    "preco_pedido": pedido.preco
  }
  
@order_router.post("/pedido/remover-item/{id_item_pedido}")
async def remover_item_pedido(id_item_pedido: int,
                                session: Session = Depends(pegar_sessao), 
                                usuario: Usuario = Depends(verificar_token)):
  """
  Rota responsável por remover um item em especifico de um pedido.
  O usuario só pode remover um item de um pedido caso esteja vinculado aquele pedido ou tenha status "admin".
  O item do pedido deve ser removido através de seu id.
  """
  item_pedido = session.query(ItemPedido).filter(ItemPedido.id == id_item_pedido).first()
  pedido = session.query(Pedido).filter(Pedido.id == item_pedido.pedido).first()

  if not item_pedido:
    raise HTTPException(status_code=400, detail="Item no pedido não encontrado")
  
  if not usuario.admin and usuario.id != pedido.usuario:
    raise HTTPException(status_code=401, detail="Você não tem permissão de realizar esta modificação.")
  
  session.delete(item_pedido)
  pedido.calcular_preco()
  session.commit()
  return{
    "mensagem": "item removido com sucesso",
    "quantidade_itens_pedido": len(pedido.itens),
    "pedido": pedido
  }

@order_router.post("/pedido/finalizar/{id_pedido}")
async def finalizar_pedido(id_pedido: int, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
  """
  Rota responsável por finalizar um pedido.
  O usuario só pode finalizar um pedido caso esteja vinculado aquele pedido ou tenha status "admin".
  O pedido deve ser finalizado através de seu id.
  """
  pedido = session.query(Pedido).filter(Pedido.id == id_pedido).first()

  if not pedido:
    raise HTTPException(status_code=400, detail="Pedido não encontrado.")
  
  if not usuario.admin and usuario.id != pedido.usuario:
    raise HTTPException(status_code=401, detail="Você não tem permissão de realizar esta modificação.")
  
  if pedido.status == "FINALIZADO":
    raise HTTPException(status_code=401, detail="O pedido solicitado já foi finalizado.")
  
  if pedido.status == "CANCELADO":
    raise HTTPException(status_code=401, detail="Um pedido já cancelado não pode ser finalizado.")
  
  pedido.status = "FINALIZADO"
  session.commit()

  return {
    "Mensagem": f"Pedido número: {pedido.id} finalizado com sucesso.",
    "pedido": pedido
  }

@order_router.get("/pedido/{id_pedido}")
async def visualizar_pedido(id_pedido: int, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
  """
  Rota responsável por visualizar pedidos.
  O usuario só pode visualizar um pedido caso esteja vinculado aquele pedido ou tenha status "admin".
  Os itens de um pedido são pesquisados utilizando o id do pedido.
  """
  pedido = session.query(Pedido).filter(Pedido.id == id_pedido).first()

  if not pedido:
    raise HTTPException(status_code=400, detail="Pedido não encontrado.")
  
  if not usuario.admin and usuario.id != pedido.usuario:
    raise HTTPException(status_code=401, detail="Você não tem permissão de realizar esta modificação.")
  
  return{
    "quantidade_itens_pedido": len(pedido.itens),
    "pedido": pedido
  }

@order_router.get("/listar/pedidos-usuario", response_model= List[ResponsePedidoSchema])
async def listar_pedidos(session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
  """
  Rota responsável exibir todos os pedidos de um usuario.
  São exibidos todos os pedidos vinculados do usuario, com seus itens inclusos.
  """
  pedidos = session.query(Pedido).filter(Pedido.usuario==usuario.id).all()
  return pedidos